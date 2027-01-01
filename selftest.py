"""Offline regression test. All HTTP requests are mocked and use temporary data."""
import asyncio, json, os, tempfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs,urlsplit,urlencode
from mcp import Client
from PIL import Image
import requests

import launch
from alibaba_seller_mcp import server
from alibaba_seller_mcp.alibaba.errors import AlibabaError


schema = """<itemSchema><field id="productTitle" type="input"/><field id="scImages" type="complex"><fields>
<field id="scImages_0" type="input"/></fields></field>
<field id="detailImage" type="multiComplex"><fields><field id="gallery" type="input"/>
<field id="images" type="multiComplex"><fields><field id="imageURL" type="input"/></fields></field></fields></field></itemSchema>"""
extra = """<field id="minOrderQuantity" type="input"><default-value>24</default-value></field>
<field id="icbuCatProp" type="complex"><fields>
<field id="p-1" name="Model Number" type="input"/>
<field id="p-2" name="Frame Material" type="singleCheck"><options><option value="7" displayName="TR90"/></options></field>
<field id="p-3" name="Brand Name" type="input"/></fields>
<default-complex-value><field id="p-1"><value inputValue="OLD">-1</value></field>
<field id="p-3"><value inputValue="ACME">-1</value></field></default-complex-value></field>
<field id="customMoreProperty" type="complex"><fields><field id="customMoreProperty_0" type="complex"><fields>
<field id="propName" type="input"/><field id="valueName" type="input"/></fields></field></fields></field>
<field id="saleProp" type="complex"><fields><field id="p-4" type="multiCheck" name="Color"/></fields></field>
<field id="sku" type="multiComplex"><fields><field id="skuOuterId" type="input"/><field id="props" type="multiCheck"/></fields>
<complex-values><field id="skuOuterId"><value>OLD-SKU</value></field></complex-values></field>
<field id="stock" type="input"><value>OLD-STOCK</value></field>"""
schema=schema.replace("</itemSchema>",extra+"</itemSchema>")
published=schema.replace("<itemSchema>",'<itemSchema catId="900">').replace('id="productTitle" type="input"/>','id="productTitle" type="input"><value>OLD Glasses</value></field>').replace('id="scImages_0" type="input"/>','id="scImages_0" type="input"><value fileId="123">https://example.invalid/OLD.png</value></field>')
sent=[]
def fake(self, url, **kw):
    p=kw.get('params') or kw['data']
    assert p['sign'] and not kw['allow_redirects']
    method=p.get('method','oauth')
    sent.append(method)
    if method=='alibaba.icbu.photobank.upload':
        assert url=='https://open-api.alibaba.com/sync' and p['session']=='test-token'
        assert kw['files']['image_bytes'][1].startswith(b'\x89PNG')
        if p.get("group_id")=="123": raise requests.Timeout("session=test-token")
        if p.get("group_id")=="456":
            body={"error_response":{"code":42,"msg":"session=test-token"}}
        else:
            n=sent.count(method)
            body={'alibaba_icbu_photobank_upload_response':{'upload_image_response':{'file_id':n,'photobank_url':f'https://example.invalid/{n}.png'}}}
    elif method=="alibaba.icbu.product.list":
        body={"total_item":1,"products":[{"id":1601111111111,"category_id":900,"subject":"OLD Glasses","status":"approved","display":"Y"}]}
    elif method=="alibaba.icbu.product.schema.render":
        assert json.loads(p["param_product_top_publish_request"])["product_id"]=="1601111111111"
        body={"data":published,"biz_success":True}
    elif method=='alibaba.icbu.product.schema.get': body={'data':schema}
    elif method=='alibaba.icbu.product.schema.add.draft':
        xml=json.loads(p['param_product_top_publish_request'])['xml']
        assert 'fileId="1"' in xml and 'https://example.invalid/2.png' in xml,xml
        if "E502" in xml:
            req=json.loads(p["param_product_top_publish_request"])
            assert "product_id" not in req and "productId" not in req and "OLD" not in xml,xml
            assert all(v in xml for v in ["ACME","E502-Black","E502-Gold","52 mm",">24<",">7<"]),xml
        body={'biz_success':True,'product_id':888}
    elif url=='https://open-api.alibaba.com/rest/auth/token/create':
        assert p['code']=='test'
        body={'access_token':'test-token','account':'mock','expires_in':3600}
    else: raise AssertionError(method)
    r=requests.Response()
    r.status_code=200
    r._content=json.dumps(body).encode()
    return r

async def check(root):
    launch.STORE=root/'state'
    launch.CURRENT=launch.STORE/'current.json'
    launch.PRODUCTS=root/'products'
    url='https://127.0.0.1:8721/callback'
    def browser(link):
        global state
        assert parse_qs(urlsplit(link).query)['redirect_uri']==[url]
        state=parse_qs(urlsplit(link).query)['state'][0]
        return True
    def paste(prompt):
        if 'Secret' in prompt: return 'test-secret'
        return url+'?'+urlencode(dict(state=state,code='test'))
    with patch('builtins.print'), patch('builtins.input',side_effect=['testkey','']), patch('getpass.getpass',side_effect=paste),patch('webbrowser.open',side_effect=browser):
        launch.authorize()
    server.ctx._config=launch.config()
    try: server.ctx.client.call('alibaba.icbu.product.schema.add')
    except AlibabaError: pass
    else: raise AssertionError("Expected no live API")
    img=launch.PRODUCTS/'SKU'
    img.mkdir(parents=True)
    os.chdir(launch.PRODUCTS)
    for name,color in [('01','red'),('02','blue')]:
        Image.new('RGB',(800,800),color).save(img/(name+'.png'))
    (img/'product.json').write_text(json.dumps({'category_id':'1','fields':{'productTitle':'Mock'},'main_images':['01.png'],'detail_images':['02.png']}))
    outside = img / 'outside.png'
    try:
        outside.symlink_to(launch.CURRENT)
    except OSError as exc:
        if getattr(exc, "winerror", None) != 1314:
            raise
        # Creating symlinks may require Developer Mode. Still check a real escape.
        outside = img / '..' / '..' / 'state' / 'current.json'
    from alibaba_seller_mcp.pathsafe import ensure_allowed, PathNotAllowedError
    try:
        ensure_allowed(str(outside), (launch.PRODUCTS,))
    except PathNotAllowedError:
        pass
    else:
        raise AssertionError('Path outside products accepted')
    async with Client(server.mcp) as c:
        async def call(name,args={},error=False):
            r=await c.call_tool(name,args)
            assert bool(r.is_error)==error, r
            assert 'test-token' not in str(r) and 'test-secret' not in str(r)
            return r.structured_content
        assert (await call('alibaba_auth_status'))['authorized']
        assert len((await call('list_local_images'))['result'])==2
        await call('read_local_media',{'path':str(outside)},True)
        args={'path':'SKU/01.png'}
        assert (await call('read_local_media',args))['width']==800
        assert (await call('product_upload_image',args))['cached']==False
        assert (await call('product_upload_image',args))['cached']==True
        assert (await call('product_create_draft',{'manifest_path':'SKU/product.json'}))['product_id']=='888'
        for g in ('123','456'): await call('product_upload_image',dict(args,group_id=g),True)
        assert sent.count('alibaba.icbu.photobank.upload')==4
        listing=(await call("product_list"))["data"]
        assert listing["total"]==1 and listing["products"][0]["category_id"]=="900"
        from alibaba_seller_mcp.similar import add_variants, parse_item_schema
        demo=parse_item_schema('<itemSchema><field id="saleProp" type="complex"><fields><field id="p-71" name="Frame Color" type="multiCheck"/><field id="p-123" name="Frame Material" type="multiCheck"/></fields></field><field id="sku" type="multiComplex"/></itemSchema>')
        variant_fields={}
        add_variants(demo,variant_fields,"SAMPLE",{"p-71":["Black","White"],"p-123":["Acetate"]})
        assert [x["skuOuterId"] for x in variant_fields["sku"]]==["SAMPLE-Black","SAMPLE-White"]
        assert all(len(row["props"])==2 for row in variant_fields["sku"])
        ref=(await call('product_reference',dict(source='https://www.alibaba.com/product-detail/Frame_1601111111111.html',remember=True)))['data']
        assert ref['category_id']=='900' and ref['title']=='OLD Glasses'
        for sub,pic in [('main','01.png'),('detail','02.png')]:
            (img/sub).mkdir()
            (img/sub/pic).write_bytes((img/pic).read_bytes())
        a=dict(model="E502",title="E502 New Glasses",folder="SKU",colors=["Black","Gold"],parameters={"镜框材质":"TR90","镜片宽度":"52 mm"})
        await call("product_preview_similar",dict(a,parameters={"镜框材质":"bad"}),True)
        preview=(await call("product_preview_similar",a))["data"]
        assert preview["attributes"]["Brand Name"]=="ACME"
        assert sent.count("alibaba.icbu.photobank.upload")==4
        arg={"preview_id":preview["preview_id"]}
        (img/"main/01.png").write_bytes((img/"02.png").read_bytes())
        await call("product_create_similar_draft",arg,True)
        (img/"main/01.png").write_bytes((img/"01.png").read_bytes())
        assert (await call("product_create_similar_draft",arg))["data"]["draft_id"]=="888"
        assert (await call("product_create_similar_draft",arg))["data"]["reused"]
        assert sent.count("alibaba.icbu.product.schema.add.draft")==2
        batch_items=[
            dict(model="E503",title="E503 New Glasses",folder="SKU",colors=["Black"],parameters={"镜框材质":"TR90"}),
            dict(model="E504",title="E504 New Glasses",folder="SKU",colors=["Gold"],parameters={"镜框材质":"TR90"})]
        bad=(await call("product_preview_batch",{"items":batch_items+[dict(batch_items[0],model="E503")]}))["data"]
        assert not bad["ready"] and bad["errors"] and "batch_id" not in bad
        bat=(await call("product_preview_batch",{"items":batch_items}))["data"]
        assert bat["ready"] and len(bat["previews"])==2
        first=(await call("product_create_batch_drafts",{"batch_id":bat["batch_id"]}))["data"]
        assert first["completed"]==2 and not first["stopped"]
        second=(await call("product_create_batch_drafts",{"batch_id":bat["batch_id"]}))["data"]
        assert second["completed"]==2 and all(r["reused"] for r in second["results"])
        assert sent.count("alibaba.icbu.product.schema.add.draft")==4
        print('MCP mock PASS',sent)

with tempfile.TemporaryDirectory() as tmp, patch.object(requests.Session,'post',fake):
    previous = Path.cwd()
    try:
        asyncio.run(check(Path(tmp).resolve()))
    finally:
        os.chdir(previous)
