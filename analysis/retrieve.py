"""Pull all DBLP RDF entries for the four conference streams and author identity evidence."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
ENDPOINT = 'https://sparql.dblp.org/sparql'
PREFIX = '''PREFIX d: <https://dblp.org/rdf/schema#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
'''
VENUES = ('ACL', 'CHI', 'EDM', 'LAK')
YEARS = range(2022, 2027)
SOURCE_TIME = '2026-12-04（臺灣時間）'

def query(name, body):
    cache = ROOT / 'rdf_queries'
    cache.mkdir(exist_ok=True)
    source = PREFIX + body
    tag = hashlib.sha256(source.encode()).hexdigest()[:12]
    result = cache / f'{name}-{tag}.json'
    if not result.exists():
        (cache / f'{name}-{tag}.rq').write_text(source)
        for attempt in range(3):
            response = requests.get(ENDPOINT, params={'query': source},
                                    headers={'Accept': 'application/sparql-results+json'},
                                    timeout=90)
            if response.ok:
                break
        response.raise_for_status()
        stripped = [
            {key: val['value'] for key, val in row.items()}
            for row in response.json()['results']['bindings']
        ]
        result.write_text(json.dumps(stripped, ensure_ascii=False))
    return json.loads(result.read_text())

def catalogue(venue, year):
    stream = f'<https://dblp.org/streams/conf/{venue.lower()}>'
    pattern = f'''
      ?s d:publishedInStream {stream} ; d:yearOfPublication "{year}"^^xsd:gYear .
    '''
    papers = query(f'{venue}-{year}', f'''
      SELECT ?s ?title ?toc ?book ?doi ?count ?withdrawn WHERE {{
        {pattern}
        ?s a d:Inproceedings ; d:title ?title .
        OPTIONAL {{ ?s d:listedOnTocPage ?toc }}
        OPTIONAL {{ ?s d:publishedInBook ?book }}
        OPTIONAL {{ ?s d:doi ?doi }}
        OPTIONAL {{ ?s d:numberOfCreators ?count }}
        BIND(EXISTS {{ ?s a d:Withdrawn }} AS ?withdrawn)
      }} ORDER BY ?s ?toc ?doi
    ''')
    expected = query(f'count-{venue}-{year}', f'''
      SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ {pattern} ?s a d:Inproceedings . }}
    ''')
    assert len({r['s'] for r in papers}) == int(expected[0]['n']), (venue,year,'count mismatch')
    procs = query(f'proc-{venue}-{year}', f'''
      SELECT DISTINCT ?s ?title ?toc WHERE {{
        {pattern}
        ?s a d:Editorship ; d:title ?title ; d:listedOnTocPage ?toc .
      }} ORDER BY ?toc
    ''')
    unique = {}
    for record in papers:
        entry = unique.setdefault(record['s'], {
            'key':record['s'].split('/rec/', 1)[1], 'title':record['title'],
            'book':record.get('book',''), 'count':int(record.get('count','0')),
            'withdrawn':record.get('withdrawn','false') in ('true','1'),
            'tocs':[], 'dois':[], 'venue':venue, 'year':year,
        })
        for key, multiple in [('toc','tocs'),('doi','dois')]:
            if record.get(key) and record[key] not in entry[multiple]:
                entry[multiple].append(record[key])
    print(venue, year, len(unique), len(procs), flush=True)
    return list(unique.values()), procs

def people(chunk):
    uris = ' '.join(f'<https://dblp.org/rec/{key}>' for key in chunk)
    rows = query('authors', f'''
      SELECT DISTINCT ?s ?author ?name WHERE {{
        VALUES ?s {{ {uris} }}
        ?s d:authoredBy ?author .
        OPTIONAL {{ ?author d:primaryCreatorName ?name }}
      }} ORDER BY ?s ?author
    ''')
    return rows

def fetch_people(keys):
    keys = sorted(set(keys))
    with ThreadPoolExecutor(max_workers=6) as pool:
        return [row for block in pool.map(people,[keys[i:i+48] for i in range(0,len(keys),48)])
                for row in block]

if __name__ == '__main__':
    with ThreadPoolExecutor(max_workers=5) as pool:
        tasks = [pool.submit(catalogue,v,y) for v in VENUES for y in YEARS]
        results = [task.result() for task in tasks]
    (ROOT/'catalogue.json').write_text(json.dumps([p for ps,_ in results for p in ps],ensure_ascii=False))
    (ROOT/'proceedings.json').write_text(json.dumps([p for _,ps in results for p in ps],ensure_ascii=False,indent=2))
