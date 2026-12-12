import json

from fastapi.testclient import TestClient

from housing.api import create_app


def test_same_server_serves_user_page_and_local_assets(tmp_path):
    with TestClient(create_app(tmp_path / 'ui.sqlite3')) as client:
        response = client.get('/')
        assert response.status_code == 200
        assert 'text/html' in response.headers['content-type']
        assert '房源清單' in response.text and '匯入房源' in response.text
        assert client.get('/assets/styles.css').status_code == 200
        assert client.get('/assets/app.mjs').status_code == 200
        assert client.get('/assets/api.mjs').status_code == 200
        assert client.get('/assets/housing.sqlite3').status_code == 404
        assert client.get('/properties').json()['properties'] == []


def test_ui_import_edit_then_server_side_filters(tmp_path):
    with TestClient(create_app(tmp_path / 'filter.sqlite3')) as client:
        request = {'json_text': '[{"租金":"8000元/月","房型":"套房","地址":"虛構示範路A棟","設備":["冷氣"]},{"租金":"5700～7700","房型":"雅房","地址":"虛構示範路B棟"}]'}
        first = client.post('/imports/preview', json=request).json()
        assert first['count'] == 2 and first['can_commit']
        request['metadata'] = [{'raw_text': '虛構 A 原文'}, {'raw_text': '虛構 B 原文'}]
        request['edits'] = [{'fields': {'租金': '月租8500元'}, 'reviewed': True}, {}]
        assert client.post('/imports/preview', json=request).json()['can_commit']
        assert client.get('/properties').json()['count'] == 0
        saved = client.post('/imports/commit', json={**request, 'request_id': 'ui-filter'}).json()
        assert saved['count'] == 2
        assert saved['properties'][0]['original_ai_fields']['租金'] == '8000元/月'
        assert client.get('/properties', params={'q': '冷氣', 'room_type': '套房', 'min_rent': 8000, 'max_rent': 9000, 'reviewed': 'true'}).json()['count'] == 1
        assert client.get('/properties', params={'q': '虛構示範路B棟'}).json()['properties'][0]['rent_monthly'] is None
        assert client.get('/properties', params={'room_type': '雅房', 'max_rent': 9000}).json()['count'] == 0
        assert client.get('/properties', params={'room_type': '雅房', 'max_rent': 9000, 'include_unknown': 'true'}).json()['count'] == 1
        assert client.get('/properties', params={'q': '找不到的設備'}).json()['count'] == 0
        assert client.get('/properties').json()['count'] == 2


def test_new_filters_reject_excessive_input(tmp_path):
    with TestClient(create_app(tmp_path / 'limits.sqlite3')) as client:
        for key in ('q', 'room_type'):
            response = client.get('/properties', params={key: 'x' * 201})
            assert response.status_code == 422
            assert response.json()['error']['details'][0]['field'] == key


def test_feature_filters_keep_unknown_and_conflicts_separate(tmp_path):
    rows = [
        {'租金': 7000, '其他': '含網路，可申請租補。', '可否養寵物': '可養寵物', '可否開伙': '可開伙'},
        {'租金': 8000, '租金補貼': False, '可否養寵物': '禁養寵物', '可否開伙': '不可開伙'},
        {'租金': 9000, '租補': True, '其他': '不可申請租補'},
        {'租金': 10000, '其他': '可申請租補，需房東同意', '可否養寵物': '可養寵物，但限小型犬'},
        {'租金': 11000},
    ]
    with TestClient(create_app(tmp_path / 'features.sqlite3')) as client:
        saved = client.post('/imports/commit', json={'json_text': json.dumps(rows), 'request_id': 'feature-filters'}).json()
        assert [p['features']['rent_subsidy'] for p in saved['properties']] == ['yes', 'no', 'unknown', 'unknown', 'unknown']
        assert client.get('/properties', params={'rent_subsidy': 'yes', 'pets': 'yes', 'cooking': 'yes', 'max_rent': 7500}).json()['count'] == 1
        assert client.get('/properties', params={'rent_subsidy': 'no', 'pets': 'no', 'cooking': 'no'}).json()['count'] == 1
        assert client.get('/properties', params={'rent_subsidy': 'unknown', 'pets': 'unknown'}).json()['count'] == 3
        assert client.get('/properties?rent_subsidy=true').status_code == 422


def test_rent_subsidy_override_on_import_and_existing_listing(tmp_path):
    db_path = tmp_path / 'overrides.sqlite3'
    payload = {'json_text': '{"租金":8000,"租補":"可以申請租補"}', 'edits': [{'rent_subsidy': 'no', 'reviewed': True}]}
    with TestClient(create_app(db_path)) as client:
        preview = client.post('/imports/preview', json=payload).json()
        assert preview['items'][0]['property']['features']['rent_subsidy'] == 'no'
        assert client.get('/properties').json()['count'] == 0
        original = client.post('/imports/commit', json={**payload, 'request_id': 'override'}).json()['properties'][0]
        path = '/properties/' + original['id']
        updated = client.patch(path, json={'rent_subsidy': 'unknown'}).json()
        assert updated['features']['rent_subsidy'] == 'unknown' and updated['reviewed'] is False
        assert updated['original_ai_fields'] == original['original_ai_fields']
        assert client.patch(path, json={'rent_subsidy': 'invalid'}).status_code == 422
    with TestClient(create_app(db_path)) as client:
        assert client.get(path).json()['features']['rent_subsidy'] == 'unknown'
        automatic = client.patch(path, json={'rent_subsidy': None}).json()
        assert automatic['features']['rent_subsidy'] == 'yes'
        assert 'rent_subsidy' not in automatic


def test_amenities_filter_requires_all_explicit_matches(tmp_path):
    rows = [
        {'租金': 7000, '設備': '陽台、飲水機；洗衣機（獨立）', '其他': '附 Wi-Fi'},
        {'租金': 8000, '設備': ['獨立陽台', '寬頻網路', '共用洗衣機', '飲水機']},
        {'租金': 9000, '設備': ['陽台', '獨立洗衣機', '有線網路'], '其他': '不提供網路'},
        {'租金': 10000, '設備': ['洗衣機'], '其他': '無陽台、獨立洗衣機待確認、網路另洽'},
    ]
    with TestClient(create_app(tmp_path / 'amenities.sqlite3')) as client:
        saved = client.post('/imports/commit', json={'json_text': json.dumps(rows), 'request_id': 'amenities'}).json()
        ids = [p['id'] for p in saved['properties']]
        selected = [('amenities', key) for key in ('balcony', 'internet', 'water_dispenser', 'private_washer')]
        assert [p['id'] for p in client.get('/properties', params=selected).json()['properties']] == ids[:1]
        assert [p['id'] for p in client.get('/properties?amenities=internet').json()['properties']] == ids[:2]
        private = client.get('/properties?amenities=private_washer').json()['properties']
        assert [p['id'] for p in private] == [ids[0], ids[2]]
        assert client.get('/properties', params=[*selected, ('max_rent', 6999)]).json()['count'] == 0
        assert client.get('/properties?amenities=unsupported').status_code == 422
