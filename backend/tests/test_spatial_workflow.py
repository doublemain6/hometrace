import uuid
from sqlalchemy import select
from app.models.core import Space, Item, Household
from app.constants import DEMO_HOUSEHOLD_ID
from test_inventory import space, item

API = '/api/v1'


def test_legacy_roots_adopted_without_changing_ids_and_root_protected(client, db):
    legacy=Space(household_id=DEMO_HOUSEHOLD_ID,name='旧住处',kind='home')
    db.add(legacy);db.flush()
    old_id=str(legacy.id)
    tree=client.get(API+'/spaces/tree').json()
    assert len(tree)==1 and tree[0]['name']=='测试家庭' and tree[0]['kind']=='home'
    assert tree[0]['children'][0]['id']==old_id
    root=tree[0]['id']
    child=space(client,'书房')
    assert child['parent_id']==root
    assert client.patch(API+'/spaces/'+child['id'],json={'parent_id':None}).status_code==400
    assert client.delete(API+'/spaces/'+root).status_code==409
    assert client.patch(API+'/spaces/'+root,json={'parent_id':child['id']}).status_code==400
    assert client.patch(API+'/spaces/'+root,json={'name':'新家庭名'}).status_code==200
    assert client.get(API+'/spaces/tree').json()[0]['name']=='新家庭名'
    assert db.get(Household,DEMO_HOUSEHOLD_ID).name=='新家庭名'


def test_location_query_scopes_descendants_without_cloud_and_filters_combine(client):
    study=space(client,'书房');drawer=space(client,'工具抽屉','drawer',study['id']);kitchen=space(client,'厨房')
    direct=item(client,study['id'],name='钢笔',colors=['blue'])
    nested=item(client,drawer['id'],name='剪刀',colors=['black'])
    item(client,kitchen['id'],name='书房摆件',colors=['red'])
    response=client.post(API+'/search',json={'q':'书房'}).json()
    assert response['search_mode']=='location' and response['total']==2
    assert {r['item_id'] for r in response['results']}=={direct['id'],nested['id']}
    assert all('位置命中：书房' in r['match_reasons'][0] for r in response['results'])
    direct_only=client.post(API+'/search',json={'q':'书房','include_descendants':False}).json()
    assert [r['item_id'] for r in direct_only['results']]==[direct['id']]
    filtered=client.post(API+'/search',json={'q':'书房','colors':['black']}).json()
    assert [r['item_id'] for r in filtered['results']]==[nested['id']]
    page=client.post(API+'/search',json={'q':'书房','limit':1,'offset':1}).json()
    assert page['total']==2 and len(page['results'])==1


def test_batch_move_is_atomic_versioned_and_idempotent(client):
    old=space(client,'原处');new=space(client,'新处')
    first=item(client,old['id'],name='一');second=item(client,old['id'],name='二')
    client.patch(API+'/items/'+second['id'],json={'expected_version':0,'name':'新名称'})
    body={'idempotency_key':str(uuid.uuid4()),'new_space_id':new['id'],'items':[{'item_id':r['id'],'expected_version':0} for r in [first,second]]}
    assert client.post(API+'/items/batch-move',json=body).status_code==409
    assert client.get(API+'/items/'+first['id']).json()['version']==0
    body['items'][1]['expected_version']=1
    response=client.post(API+'/items/batch-move',json=body)
    assert response.status_code==200 and response.json()['total']==2
    assert client.post(API+'/items/batch-move',json=body).json()==response.json()
    assert all(r['current_space_id']==new['id'] for r in response.json()['results'])
    assert len(client.get(API+'/items/'+first['id']+'/history').json())==2


def test_batch_move_foreign_item_and_item_layout_rejected(client,db):
    room=space(client,'房间');other=space(client,'其他房间');record=item(client,room['id'])
    home=Household(name='他人家庭');db.add(home);db.flush()
    foreign=Item(household_id=home.id,name='私人物品');db.add(foreign);db.commit()
    body={'idempotency_key':str(uuid.uuid4()),'new_space_id':other['id'],'items':[{'item_id':str(foreign.id),'expected_version':0}]}
    assert client.post(API+'/items/batch-move',json=body).status_code==404
    layout={'expected_version':0,'placements':[],'item_placements':[{'item_id':record['id'],'x':10,'y':20}]}
    saved=client.put(API+'/spaces/'+room['id']+'/map',json=layout)
    assert saved.status_code==200 and saved.json()['item_placements'][0]['x']==10
    assert client.put(API+'/spaces/'+other['id']+'/map',json=layout).status_code==400
    client.post(API+'/items/'+record['id']+'/move',json={'new_space_id':other['id'],'expected_version':0,'idempotency_key':str(uuid.uuid4())})
    assert client.get(API+'/spaces/'+room['id']+'/map').json()['item_placements']==[]
