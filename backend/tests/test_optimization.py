from datetime import datetime,timedelta,timezone
import json
import pytest
from sqlalchemy import select,func
from test_pr06 import client_db,role
from app.models import VideoSnapshot,AlgorithmConfig,Score
from app.scoring.initialize_configs import read_initial_rules

@pytest.mark.parametrize("age", [0, 5, 20])
def test_extras_transaction_and_recalculation(client_db, age):
 c,engine,factory=client_db
 with factory() as s:
  rules=read_initial_rules()
  for k,v in rules.items():s.add(AlgorithmConfig(config_key=k,config_value=json.dumps(v)))
  s.add(AlgorithmConfig(config_key='up_standards_UP',config_value=json.dumps({k:vs for k,vs in {'play':[1,2,3,4,5],'interact':[.01,.02,.03,.04,.05],'jump_3s':[.1,.2,.3,.4,.5],'progress':[.1,.2,.3,.4,.5],'convert':[.001,.002,.003,.004,.005]}.items()})))
  v=s.get(VideoSnapshot,1);v.publish_date=(datetime.now(timezone.utc)-timedelta(days=age)).date();v.raw_payload={'fields':{'播放量':3,'互动率':.03,'3s跳出率':.3,'平均播放进度':.3,'播转粉率':.003,'排行':['全站']}}
  s.commit()
 role('member');assert c.put('/api/admin/videos/1/extras',json={'difficulty':'S'}).status_code==403
 role('admin')
 body={'difficulty':'S','efficiency':'按时','traffic_ratio':.4}
 response=c.put('/api/admin/videos/1/extras',json=body);assert response.status_code==200,response.text
 score=response.json()['total_score']
 with factory() as s:
  assert s.get(VideoSnapshot,1).raw_payload['fields']['制作难度']=='S'
  assert float(s.scalar(select(Score.score).where(Score.video_snapshot_id==1)))==float(score)
 assert c.put('/api/admin/videos/1/extras',json=body).status_code==200
 with factory() as s:assert s.scalar(select(func.count()).select_from(Score).where(Score.video_snapshot_id==1))==1
 assert c.put('/api/admin/videos/1/extras',json={**body,'traffic_ratio':2}).status_code==422
 with factory() as s:
  cfg=s.scalar(select(AlgorithmConfig).where(AlgorithmConfig.config_key=='up_standards_UP'));s.delete(cfg);s.commit()
 assert c.put('/api/admin/videos/1/extras',json={**body,'difficulty':'A'}).status_code==409
 with factory() as s:assert s.get(VideoSnapshot,1).raw_payload['fields']['制作难度']=='S'

def test_multiselect_age_sort_and_exports(client_db):
 c,_,_=client_db;role('admin')
 assert c.get('/api/scores/filters').json()['directors']==['编导甲']
 assert c.get('/api/member/scores',params={'is_published_15_days':True}).json()['total']==0
 data=c.get('/api/admin/scores',params=[('up_names','UP'),('directors','编导甲'),('sort_by','total_score'),('sort_order','asc')]).json()
 scores=[x['total_score'] for x in data['items']];assert scores==sorted(scores)
 for format in ['csv','xlsx']:
  response=c.get('/api/admin/scores/export',params={'format':format,'up_names':'不存在'})
  assert response.status_code==200
  if format=='csv':assert '播放得分' in response.text
  else:assert response.content.startswith(b'PK')
 role('member');assert c.get('/api/admin/scores/export').status_code==403


def test_global_scope(client_db):
 c,_,factory=client_db;role('admin')
 from datetime import date
 with factory() as session:
  session.get(VideoSnapshot,1).publish_date=date(2026,9,30)
  session.get(VideoSnapshot,2).up_name="善良的诚哥"
  session.add(AlgorithmConfig(config_key="up_standards_善良的诚哥",config_value="{}"))
  session.commit()
 for path in ['/api/admin/scores','/api/member/scores']:
  data=c.get(path).json();assert data['total']==5
  assert {1,2}.isdisjoint({v['id'] for v in data['items']})
 assert "善良的诚哥" not in c.get('/api/scores/filters').text
 assert "善良的诚哥" not in c.get('/api/admin/configs').text
 assert {1,2}.isdisjoint({v['id'] for v in c.get('/api/member/dashboard').json()['videos']})


def test_dynamic_filter_alias(client_db):
 c,_,factory=client_db;role('admin')
 from datetime import date
 with factory() as session:
  first=session.get(VideoSnapshot,1)
  first.raw_payload={"fields":{"编导":"顾抒桐"}}
  first.up_name="动态新增UP"
  second=session.get(VideoSnapshot,2)
  second.up_name="过期UP";second.publish_date=date(2026,9,30)
  second.raw_payload={"fields":{"编导":"历史编导"}}
  session.commit()
 options=c.get('/api/scores/filters').json()
 assert '动态新增UP' in options['up_names'] and '过期UP' not in options['up_names']
 assert 'tt' in options['directors'] and '顾抒桐' not in options['directors'] and '历史编导' not in options['directors']
 for path in ['/api/admin/scores','/api/member/scores']:
  response=c.get(path,params={'directors':'tt'}).json()
  assert response['total']==1 and response['items'][0]['id']==1

def test_dynamic_scores_export(client_db):
    import csv
    from io import BytesIO, StringIO
    from openpyxl import load_workbook
    c, _, _ = client_db
    role("admin")
    params = dict(filters=json.dumps({"logic":"or","conditions":[
        {"field":"total_score","operator":"between","value":[87,89]},
        {"field":"title","operator":"contains","value":"标题"}]}),
        sorts=json.dumps([{"field":"play_count","order":"desc"},{"field":"total_score","order":"desc"}]))
    expected = [4,3,2,1]
    for path in ("admin","member"):
        result = c.get(f"/api/{path}/scores",params={**params,"page_size":2,"page":2}).json()
        assert result["total"] == 4 and [v["id"] for v in result["items"]] == expected[2:]
    for fmt in ("csv","xlsx"):
        res = c.get("/api/admin/scores/export",params={**params,"format":fmt})
        rows = csv.reader(StringIO(res.text)) if fmt=="csv" else load_workbook(BytesIO(res.content)).active.values
        assert [int(row[0]) for row in list(rows)[1:]] == expected
    for bad in ("{", '{"conditions":[{"field":"raw_payload","operator":"is_empty"}]}'):
        assert c.get("/api/member/scores",params={"filters":bad}).status_code == 422


@pytest.mark.parametrize("field", ["播放量","互动率","3s跳出率","平均播放进度","播转粉率","制作难度","时效情况","投流情况"])
def test_missing_data_only(client_db, field):
    import csv
    from io import BytesIO, StringIO
    from openpyxl import load_workbook
    c, _, factory = client_db
    role("admin")
    complete = dict(播放量=0, 互动率=0, 平均播放进度=0, 播转粉率=0, 制作难度="A", 时效情况="按时", 投流情况=0)
    complete["3s跳出率"] = 0
    with factory() as session:
        for i in range(1, 5):
            fields = complete.copy()
            if i == 1:
                fields.pop(field)
            elif i == 2:
                fields[field] = None
            elif i == 3:
                fields[field] = ""
            video = session.get(VideoSnapshot, i)
            video.video_title = "缺失测试"
            video.raw_payload = {"fields": fields}
        session.commit()
    params = dict(missing_data_only=True, filters=json.dumps({"conditions":[{"field":"title","operator":"contains","value":"缺失测试"}]}), sorts=json.dumps([{"field":"total_score","order":"desc"}]))
    for path in ("admin", "member"):
        result = c.get(f"/api/{path}/scores", params=params).json()
        ids = [v["id"] for v in result["items"]]
        assert set(ids) == {1,2,3}
    for fmt in ("csv", "xlsx"):
        res = c.get("/api/admin/scores/export", params={**params,"format":fmt})
        rows = csv.reader(StringIO(res.text)) if fmt=="csv" else load_workbook(BytesIO(res.content)).active.values
        assert [int(row[0]) for row in list(rows)[1:]] == ids
