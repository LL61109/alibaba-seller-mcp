"""Create new eyewear drafts from live seller listings. No product update endpoint."""
from __future__ import annotations

import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .alibaba.errors import AlibabaError
from .alibaba.manifest import ProductManifest
from .alibaba.products import DEFAULT_VERSION
from .alibaba.schema import parse_item_schema
from .alibaba.values import build_cat_props, build_sale_props, missing_required
from .files.readers import IMAGE_EXTS, read_image
from .pathsafe import ensure_allowed
from .storage import atomic_write
from .text_format import clean_title, enforce_length

# Only reusable business settings are copied. Media, free-form descriptions,
# seller SKU identifiers, stock and product metadata are deliberately omitted.
COMMON = set("""
icbuCatProp productGroup saleType scPrice priceUnit priceCurrency currency
ladderPrice minOrderQuantity minPrice maxPrice priceRange unitPrice
ladderPeriod deliveryTime supplyAbility packagingDetails packaging
packingDetails packageSize packageWeight packageType grossWeight
shippingTemplate freightTemplate freightTemplateId shippingTemplateId
transportTemplate logisticsTemplate shippingMethod deliveryMethod
deliveryPort port paymentTerms tradeTerms tradeTerm placeOfOrigin
companyDesc companyFaqDesc productDescType samplePrice sampleService
customizationService processingTime
""".split())
ALIASES = {
    "型号": ["Model Number", "Model No", "Model"],
    "镜框材质": ["Frame Material", "Frames Material"],
    "镜片材质": ["Lenses Material", "Lens Material"],
    "镜框颜色": ["Frame Color", "Frames Color"],
    "镜片颜色": ["Lenses Color", "Lens Color"],
    "框型": ["Frame Shape", "Shape"], "性别": ["Gender"],
    "镜片宽度": ["Lens Width"], "鼻梁宽度": ["Bridge Width", "Bridge Size"],
    "镜腿长度": ["Temple Length", "Temple Size"], "镜片高度": ["Lens Height"],
    "镜框宽度": ["Frame Width", "Total Width"], "重量": ["Weight"],
}
STALE = re.compile(r"model|style.?no|part.?number|sku|barcode|certif|frame.?colou?r|lens(es)?.?colou?r|型号|证书|颜色", re.I)
BLOCK = re.compile(r"video|image|photo|stock|inventory|sku|productid|itemid|barcode|sellerid|fileid|picurl|certificat",re.I)


def canonical(s):
    return re.sub(r"[\W_]", "", str(s)).casefold()


def product_id(source):
    s = source.strip()
    if s.isascii() and s.isdigit() and int(s)>0:
        return s
    u = urlsplit(s if "://" in s else "https://" + s)
    if u.hostname and (u.hostname == "alibaba.com" or u.hostname.endswith(".alibaba.com")):
        match = re.search(r"(?:_|/)(\d+)(?:\.html?)?/?$", u.path)
        if match:
            return match[1]
        for k, vals in parse_qs(u.query).items():
            if k.lower() in {"productid", "product_id"} and re.fullmatch("[0-9]+", vals[0]):
                return vals[0]
    raise ValueError("请提供自己店铺的数字商品 ID 或带商品 ID 的 Alibaba.com 完整商品链接。")


def scalar(node):
    val = node.text or node.get("value","")
    attrs = {k:v for k,v in node.attrib.items() if k in {"inputValue","valueName","unit"}}
    return {"__value__":val, "__attrs__":attrs} if attrs else val


def read_values(parent, specs):
    """Read both filled schema and older default-value variants."""
    out = {}
    for f in parent.findall("field"):
        key = f.get("id","")
        sf = specs.get(key)
        if not sf or sf.type=="label" or BLOCK.search(canonical(key)):
            continue
        children = {c.id:c for c in sf.children}
        if sf.type in ("complex","multiComplex"):
            rows = []
            for tag in ("complex-values","complex-value","default-complex-values","default-complex-value"):
                groups = f.findall(tag)
                if groups:
                    for group in groups:
                        nested = group.findall("complex-value") or group.findall("default-complex-value") or [group]
                        rows.extend(read_values(n, children) for n in nested)
                    break
            if not rows and f.find("fields") is not None:
                rows = [read_values(f.find("fields"),children)]
            rows = [r for r in rows if r]
            if rows:
                out[key] = rows if sf.type=="multiComplex" else rows[0]
        else:
            for path in ("values/value","value","default-values/value","default-values/default-value","default-value"):
                items = [scalar(x) for x in f.findall(path) if x.text or x.get("inputValue") or x.get("value")]
                if items:
                    out[key] = items if sf.type in {"multiInput","multiCheck"} else items[0]
                    break
    return out


def text_value(v):
    if isinstance(v,dict) and "__value__" in v:
        return v.get("__attrs__",{}).get("inputValue") or v["__value__"]
    return v


def display(sf, value):
    if isinstance(value,list):
        return [display(sf,v) for v in value]
    value = text_value(value)
    return next((o["displayName"] for o in sf.options if o["value"]==value),value)


def save(path, obj):
    atomic_write(path,json.dumps(obj,ensure_ascii=False,sort_keys=True))


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def list_products(ctx,subject="",page=1,page_size=10,pid=""):
    if not 1<=page_size<=30 or page<1:
        raise ValueError("页码从 1 开始，每页最多 30 款。")
    params={"current_page":page,"page_size":page_size,"language":"ENGLISH"}
    if subject.strip():
        params["subject"]=subject.strip()
    if pid:
        params["id"]=pid
    body=ctx.client.call("alibaba.icbu.product.list",params,access_token=ctx.auth.get_valid_token())
    body=body.get("alibaba_icbu_product_list_response",body)
    rows=body.get("products") or []
    if isinstance(rows,dict):
        rows=rows.get("alibaba_product_brief_response") or []
    result=[]
    for row in rows:
        if not row.get("id"):
            continue
        result.append(dict(source_id=str(row["id"]),category_id=str(row.get("category_id") or ""),
                           title=row.get("subject"),status=row.get("status"),display=row.get("display"),
                           url=row.get("pc_detail_url")))
    return dict(page=page,total=body.get("total_item"),products=result)


def read_reference(ctx, source, category, token):
    pid = product_id(source)
    if category and not re.fullmatch("[0-9]+",category):
        raise ValueError("类目 ID 需要是数字。")
    def fetch(cat):
        req = {"product_id":pid,"language":"en_US","version":DEFAULT_VERSION}
        if cat:
            req["cat_id"]=cat
        r=ctx.client.call(ctx.config.method_schema_render,
                 {"param_product_top_publish_request":json.dumps(req)},access_token=token)
        r=r.get("alibaba_icbu_product_schema_render_response",r)
        if not r.get("data") or str(r.get("biz_success")).lower()=="false":
            raise ValueError("未读到母款，请核对已发布商品 ID、类目及 schema.render 权限。")
        try:
            root=ET.fromstring(r["data"])
        except ET.ParseError as exc:
            raise ValueError("返回的商品 XML 解析失败，未上传。") from exc
        resolved = r.get("cat_id") or r.get("category_id") or root.get("catId") or root.get("categoryId")
        for key in ("catId","categoryId","cat_id","category_id"):
            resolved = resolved or root.findtext(f"./field[@id='{key}']/value") or root.findtext(f"./field[@id='{key}']/default-value")
        if resolved and cat and str(resolved)!=cat:
            raise ValueError("母款实际类目与传入的类目不一致。")
        return root, str(resolved or cat), parse_item_schema(r["data"])
    def detect_category():
        try:
            rows=list_products(ctx,pid=pid)["products"]
            for row in rows:
                if row["source_id"]==pid and row["category_id"].isdigit():
                    return row["category_id"]
        except AlibabaError:
            pass
        try:
            ids = ctx.client.call(ctx.config.method_product_id_encrypt,{"product_id":pid,"language":"ENGLISH"},access_token=token)
            secret_id = ids.get("secret_id") or ids.get("secretId")
            if secret_id:
                detail=ctx.client.call("alibaba.icbu.product.get",{"product_id":secret_id,"language":"ENGLISH"},access_token=token)
                info=detail.get("alibaba_icbu_product_get_response",detail).get("product") or {}
                cat=str(info.get("category_id") or info.get("categoryId") or "")
                if re.fullmatch("[0-9]+",cat):
                    return cat
        except AlibabaError:
            pass
        raise ValueError("未能自动识别类目。首次选择母款时请额外提供 category_id，并确认商品读取权限。")
    if category:
        root,cat,fields=fetch(category)
    else:
        try:
            root,cat,fields=fetch("")
        except (AlibabaError,ValueError):
            root,cat,fields=fetch(detect_category())
        if not cat:
            cat=detect_category()
    if not re.fullmatch("[0-9]+",cat):
        raise ValueError("母款类目无效。")
    old=read_values(root,{f.id:f for f in fields})
    if not old.get("productTitle"):
        raise ValueError("未能解析母款标题，已停止，避免生成空白草稿。")
    return pid,cat,old,fields


def select(ctx,source,category,remember):
    file=ctx.config.state_dir/"reference.json"
    if not source:
        if not file.exists():
            raise ValueError("还未选择母款，请先提供已发布商品链接或数字 ID。")
        ref=json.loads(file.read_text(encoding="utf-8"))
        source,category=ref["source"],category or ref["category"]
    token=ctx.auth.get_valid_token()
    pid,cat,old,fields=read_reference(ctx,source,category,token)
    if remember:
        save(file,{"source":pid,"category":cat})
    return token,pid,cat,old,fields


def children(fields,key):
    return {c.id:c for f in fields if f.id==key for c in f.children}


def inspect_reference(ctx,source,category,remember):
    _,pid,cat,old,fields=select(ctx,source,category,remember)
    return dict(source_id=pid,category_id=cat,title=text_value(old["productTitle"]),remembered=remember,
                available_settings=sorted(COMMON.intersection(old)),
                attributes=[{"id":k,"name":sf.name,"current":display(sf,old.get("icbuCatProp",{}).get(k)),
                             "required":sf.required,"options":[o["displayName"] for o in sf.options[:50]]}
                            for k,sf in children(fields,"icbuCatProp").items()],
                sale_options=[{"id":k,"name":sf.name,"current":display(sf,old.get("saleProp",{}).get(k)),
                               "options":[o["displayName"] for o in sf.options[:50]]}
                              for k,sf in children(fields,"saleProp").items()])


def match(specs,name):
    names = {canonical(n) for n in [name,*ALIASES.get(name,[])]}
    found = [sf for sf in specs.values() if sf.id==name or sf.id=="p-"+name or canonical(sf.name) in names]
    if len(found)>1:
        raise ValueError(f"{name} 匹配多个字段，请改用字段 ID。")
    return found[0] if found else None


def inherit(old,fields):
    dest={f.id:f for f in fields if f.type!="label" and f.rules.get("disableRule")!="true"}
    values={}
    excluded=[]
    for k,v in old.items():
        if k not in COMMON or k not in dest or re.search(r"https?://|<img\b",str(v),re.I):
            excluded.append(k)
            continue
        if k=="icbuCatProp":
            props=children(fields,k)
            keep={}
            for key,val in v.items():
                sf=props.get(key)
                if not sf or STALE.search(sf.name) or sf.rules.get("disableRule")=="true":
                    excluded.append(sf.name if sf else key)
                    continue
                keep[key]=val
            if keep:
                values[k]=keep
        else:
            values[k]=v
    return values,excluded


def pictures(root,folder,main,detail):
    def files(base):
        if not base.is_dir():
            return []
        return sorted(p.relative_to(root).as_posix() for p in base.iterdir()
                      if p.suffix.lower() in IMAGE_EXTS and not p.name.startswith(".") and p.is_file() and not p.is_symlink())
    if folder:
        base=ensure_allowed(folder,[root])
        if not base.is_dir():
            raise ValueError("找不到新款图片文件夹。")
        if main is None:
            main=files(ensure_allowed(str(base/"main"),[root])) or files(base)
        if detail is None:
            detail=files(ensure_allowed(str(base/"detail"),[root]))
    if not main or len(main)>6:
        raise ValueError("请提供 1 到 6 张新主图，必需明确选图，避免错误覆盖。")
    hashes={}
    result=[]
    for paths in (main,detail or []):
        rels=[]
        for name in paths:
            p=ensure_allowed(name,[root])
            img=read_image(str(p))
            rel=p.relative_to(root).as_posix()
            hashes[rel]=hashlib.sha256(img.data).hexdigest()
            rels.append(rel)
        result.append(rels)
    return *result,hashes


def add_variants(fields,values,model,dimensions):
    """Combine fixed values with one varying dimension, preserving Alibaba property IDs."""
    sale=next((s for s in fields if s.id=="saleProp"),None)
    if not sale or not any(f.id=="sku" for f in fields):
        raise ValueError("当前类目未提供 SKU 结构。")
    if any(s.required and s.id not in dimensions for s in sale.children):
        raise ValueError("请补全类目所需销售规格。")
    if sum(len(seq)>1 for seq in dimensions.values())>1:
        raise ValueError("请一次只让一个规格有多个值，避免生成不存在的组合。")
    props=build_sale_props(sale,dimensions)
    if not props or set(props)!=set(dimensions):
        raise ValueError("销售规格映射失败。")
    keys=sorted(props,key=lambda key:(-len(props[key]),key))
    rows=[]
    for i in range(len(props[keys[0]])):
        links=[]
        for k in keys:
            field_id=k.removeprefix("p-")
            item=props[k][i if len(props[k])>1 else 0]
            val=item["__value__"]
            label=item["__attrs__"]["inputValue"]
            links.append({"__value__":f"{field_id}:{val}","__attrs__":{
                "propId":field_id,"propName":k,"propValueId":val,"propValueName":label}})
        code=model+"-"+links[0]["__attrs__"]["propValueName"]
        if len(code)>64:
            raise ValueError("SKU 编码过长。")
        rows.append({"skuOuterId":code,"props":links})
    values.update(saleProp=props,sku=rows)


def preview(ctx,model,title,folder,parameters,colors,source,category,main,detail,tiers,omit,description):
    model=model.strip()
    title=enforce_length(clean_title(title))
    if not model or not title:
        raise ValueError("必须提供新款型号和英文标题。")
    root=ctx.config.allowed_paths[0]
    main,detail,hashes=pictures(root,folder,main,detail)
    token,pid,cat,old,_=select(ctx,source,category,False)
    fields=ctx.products.get_schema_fields(cat,token)
    specs={f.id:f for f in fields if f.type!="label" and f.rules.get("disableRule")!="true"}
    for key in ["productTitle","scImages"]+(["detailImage"] if detail else []):
        if key not in specs:
            raise ValueError(f"该类目未开放 {key}，请核对类目规则。")
    values,excluded=inherit(old,fields)
    attrs=children(fields,"icbuCatProp")
    updates={}
    choices=children(fields,"saleProp")
    dimensions={}
    custom={}
    warnings=[]
    for key in omit:
        if key in values:
            values.pop(key)
        else:
            sf=match(attrs,key)
            if not sf:
                raise ValueError(f"无法识别需要排除的属性 {key}")
            values.get("icbuCatProp",{}).pop(sf.id,None)
    for k,v in {"型号":model,**parameters}.items():
        sf=match(attrs,k)
        items=v if isinstance(v,list) else [v]
        if not items or any(not isinstance(x,(int,float,str)) or not str(x).strip() for x in items):
            raise ValueError(f"请检查属性 {k} 的值。")
        sale_spec=match(choices,k)
        if sale_spec and (not sf or k in {"镜框材质","镜框颜色","镜片颜色","镜片材质"}):
            if sale_spec.id in dimensions:
                raise ValueError(f"请勿重复指定销售规格 {k}")
            dimensions[sale_spec.id]=[str(x).strip() for x in items]
            if not sf:
                continue
        if sf:
            if sf.id in updates or sf.type not in {"input","multiCheck","singleCheck"} or sf.rules.get("disableRule")=="true":
                raise ValueError(f"重复或不支持的属性 {k}")
            if len(items)>1 and sf.type!="multiCheck":
                raise ValueError(f"{k} 只能选择一项。")
            if sf.max_length and any(len(str(x))>sf.max_length for x in items):
                raise ValueError(f"{k} 超出长度限制。")
            if sf.options and sf.type.endswith("Check"):
                valid={str(o[a]).casefold() for o in sf.options for a in ["displayName","value"]}
                if any(str(x).strip().casefold() not in valid for x in items):
                    raise ValueError(f"{k} 取值不符，请使用母款类目选项。")
            updates[sf.id]=v
        else:
            if k not in ALIASES and not re.fullmatch(r"[a-zA-Z0-9 ./()-]+",k):
                raise ValueError(f"未匹配 {k}，请用实际类目字段或英文自定义属性名。")
            name=ALIASES.get(k,[k])[0]
            val=", ".join(map(str,items))
            if "customMoreProperty" not in specs or not val.isascii():
                raise ValueError(f"未找到 {k} 的可用字段，请核对类目及英文属性值。")
            idx=f"customMoreProperty_{len(custom)}"
            if specs["customMoreProperty"].children and idx not in children(fields,"customMoreProperty"):
                raise ValueError(f"自定义属性数量超出当前类目可用位置，未能填写 {name}。")
            custom[idx]={"propName":name,"valueName":val}
            warnings.append(f"{k} 写入自定义属性 {name}")
    if updates:
        values.setdefault("icbuCatProp",{}).update(build_cat_props(specs["icbuCatProp"],updates))
    if custom:
        values["customMoreProperty"]=custom
    values["productTitle"]=title
    if description:
        if "textDesc" not in specs:
            raise ValueError("当前类目不支持 textDesc。")
        values["textDesc"]=description
    if colors:
        color=next((s for name in ("Frame Color","Frame Colour","Color","Colour") if (s:=match(choices,name))),None)
        if not color or color.id in dimensions:
            raise ValueError("未找到镜框颜色规格或已在参数中指定镜框颜色。")
        dimensions[color.id]=[x.strip() for x in colors]
    for key,seq in dimensions.items():
        if not all(seq) or len({x.casefold() for x in seq})!=len(seq):
            raise ValueError("销售规格不能为空或重复。")
        spec=choices[key]
        unknown=[v for v in seq if v.casefold() not in {o["displayName"].casefold() for o in spec.options}]
        if unknown:
            warnings.append(f"{spec.name} 将按自定义销售规格提交 {unknown}")
    if dimensions:
        add_variants(fields,values,model,dimensions)
    skipped=[s.name for k,s in choices.items() if k in old.get("saleProp",{}) and k not in dimensions]
    if skipped:
        warnings.append("未沿用母款销售规格，请核对 "+", ".join(skipped))
    if tiers:
        if not {"scPrice","ladderPrice"}.issubset(specs) or len(tiers)>4:
            raise ValueError("当前类目不支持该阶梯价，最多 4 档。")
        last=0
        steps={}
        for i,pair in enumerate(tiers):
            if len(pair)!=2 or not pair[0].is_integer() or pair[0]<=last or not 0<pair[1]<float("inf"):
                raise ValueError("价格按 [起订数量,单价] 填写，数量为递增正整数。")
            last=int(pair[0])
            steps[f"ladderPrice_{i}"]={"quantity":str(last),"price":str(pair[1])}
        for k in ("minPrice","maxPrice","unitPrice","priceRange"):
            values.pop(k,None)
        values.update(scPrice="1",ladderPrice=steps)
        if "minOrderQuantity" in specs:
            values["minOrderQuantity"]=str(int(tiers[0][0]))
    if not detail:
        warnings.append("没有新详情图，旧详情图不会复制。")
    missing=missing_required(fields,values)
    missing.extend(f.name or f.id for f in specs.values() if f.required and f.id not in values
                   and f.id!="scImages" and not (f.id=="detailImage" and detail))
    plan={"source_id":pid,"model":model,"hashes":hashes,"schema":digest([f.to_dict() for f in fields]),
          "manifest":{"category_id":cat,"fields":values,"main_images":main,"detail_images":detail}}
    code=digest(plan)
    path=ctx.config.state_dir/"previews"/(code+".json")
    if not path.exists() or json.loads(path.read_text(encoding="utf-8"))["state"]=="ready":
        save(path,{"state":"ready","plan":plan,"at":time.time()})
    return dict(preview_id=code,source_id=pid,source_title=text_value(old["productTitle"]),category_id=cat,
                model=model,title=title,main_images=main,detail_images=detail,
                inherited_settings={k:v for k,v in values.items() if k in COMMON and k!="icbuCatProp" and v==old.get(k)},
                attributes={attrs[k].name or k:display(attrs[k],v) for k,v in values.get("icbuCatProp",{}).items()},
                sale_parameters={choices[k].name:seq for k,seq in dimensions.items()},
                custom_attributes=custom,sku_codes=[r["skuOuterId"] for r in values.get("sku",[])],
                pricing=values.get("ladderPrice"),description=description,
                excluded=excluded,missing_required=sorted(set(missing)),warnings=warnings,
                submission_state=json.loads(path.read_text(encoding="utf-8"))["state"])


def submit(ctx,code):
    if not re.fullmatch("[a-f0-9]{64}",code):
        raise ValueError("预览编号无效。")
    path=ctx.config.state_dir/"previews"/(code+".json")
    if not path.is_file():
        raise ValueError("当前店铺没有这个预览，请重新预览。")
    record=json.loads(path.read_text(encoding="utf-8"))
    if record["state"]=="done":
        return dict(record["result"],reused=True)
    if record["state"]!="ready":
        raise ValueError("上次提交结果未确认，请先检查草稿箱，已暂停重复提交。")
    plan=record["plan"]
    if digest(plan)!=code or time.time()-record["at"]>86400:
        raise ValueError("预览已变化或过期，请重新预览。")
    data=plan["manifest"]
    root=ctx.config.allowed_paths[0]
    if pictures(root,"",data["main_images"],data["detail_images"])[2]!=plan["hashes"]:
        raise ValueError("图片已变化，请重新预览。")
    token=ctx.auth.get_valid_token()
    schema=ctx.products.get_schema_fields(data["category_id"],token)
    if digest([f.to_dict() for f in schema])!=plan["schema"]:
        raise ValueError("类目规则已改变，请重新预览。")
    manifest=ProductManifest(data,root,allowed_roots=[root])
    record["state"]="pending"
    save(path,record)
    r=ctx.products.publish_product(manifest,token,draft=True,schema_fields=schema)
    if str(r.get("biz_success")).lower()=="false":
        record["state"]="ready"
        save(path,record)
        raise ValueError("平台拒绝创建草稿，请核对类目必填项、价格及图片。")
    if not r.get("product_id") or str(r["product_id"])==plan["source_id"]:
        raise ValueError("未确认新草稿编号，请核对店铺草稿箱。")
    result=dict(source_id=plan["source_id"],draft_id=r["product_id"],model=plan["model"],
                missing_required=r["missing_required"],reused=False,live=False)
    save(path,{"state":"done","result":result})
    return result
