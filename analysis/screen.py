"""Screen DBLP conference papers by proceedings and normalized titles."""
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from retrieve import ROOT, VENUES, YEARS, query
from edm_tracks import norm

MAIN = {
    venue: {year:{f'{venue.lower()}{year}'} for year in YEARS}
    for venue in VENUES if venue != 'ACL'
}
MAIN['ACL'] = {y:{f'acl{y}-1',f'acl{y}-2'} for y in YEARS}
MAIN['ACL'][2024].add('acl2024short')

RULES = {
    '大型語言模型': r'\b(?:large(?:[- ]scale)?(?:[- ]pretrained)?[- ]language[- ]models?|llms?|mllms?|sllms?|vlms?|vision[- ]language[- ]models?|multimodal[- ]large[- ]language[- ]models?)\b',
    '生成式 AI／模型': r'\b(?:generative[- ](?:ai|artificial[- ]intelligence|models?|language[- ]models?|foundation[- ]models?|assistants?|agents?|chatbots?)|gen[- ]?ai|aigc|ai[- ]generated|llm[- ]generated)\b',
    '指名生成模型': r'\b(?:chat[- ]?gpt|gpts?|gpt[- ]?(?:[2345](?:\.\d)?[a-z]?|neo(?:x)?|j)|instruct[- ]?gpt|code[- ]?llama|llama[- ]?[123](?:\.\d)?|llama[- ]?index|vicuna|alpaca|mistral[- ](?:7b|small|large)|mixtral|flan[- ]?t5|dall[- ]?e(?:[- ]?[23])?|stable[- ]diffusion|mid[- ]?journey|gemini[- ]?(?:[123](?:\.\d)?|pro|ultra|flash)|claude[- ]?(?:[234](?:\.\d)?|opus|sonnet|haiku)|deep[- ]?seek|qwen(?:[- ]?[123](?:\.\d)?)[a-z]?)\b',
    '生成式技術／應用': r'\b(?:generative[- ]pre[- ]?train(?:ing|ed)|diffusion[- ]models?|denoising[- ]diffusion|latent[- ]diffusion|generative[- ]adversarial[- ]networks?|text[- ]to[- ](?:image|video|3d|speech|code|music)|(?:image|video|code|text|speech|music)[- ]generation|foundation[- ]models?|language[- ]models?|retrieval[- ]augmented[- ]generation|instruction[- ]tuning|in[- ]context[- ]learning|chain[- ]of[- ]thought|prompt[- ]engineering|generative[- ]agents?|ai[- ](?:art|writing|image[- ]generators?)|ai[- ](?:co[- ]?writ\w+|assisted[- ]writing)|ai[- ](?:chatbots?|companions?))\b',
}
NARROW = set(RULES) - {'生成式技術／應用'}
PATTERNS = {k:re.compile(v,re.I) for k,v in RULES.items()}

def normal(title):
    text = unicodedata.normalize('NFKC',title).casefold()
    text = re.sub(r'[\u2010-\u2015\u2212]', '-', text)
    text = re.sub(r'[\u200b\u00ad]', '', text)
    return ' '.join(text.split())

def main_toc(url):
    return url.rstrip('/').rsplit('/',1)[-1].removesuffix('.html')

def part_of(volumes):
    listing = ' '.join(f'<{v["s"]}>' for v in volumes)
    return query('part-of-main',f'''
      SELECT DISTINCT ?s ?p ?title ?book ?doi ?count ?withdrawn WHERE {{
        VALUES ?p {{ {listing} }}
        ?s a d:Inproceedings ; d:publishedAsPartOf ?p ; d:title ?title .
        OPTIONAL {{ ?s d:publishedInBook ?book }}
        OPTIONAL {{ ?s d:doi ?doi }}
        OPTIONAL {{ ?s d:numberOfCreators ?count }}
        BIND(EXISTS {{ ?s a d:Withdrawn }} AS ?withdrawn)
      }} ORDER BY ?s ?p ?doi
    ''')

def prepare():
    catalogue = json.loads((ROOT/'catalogue.json').read_text())
    proceedings = json.loads((ROOT/'proceedings.json').read_text())
    by_key = {p['key']:p for p in catalogue}
    volumes = {}
    for proc in proceedings:
        slug = main_toc(proc['toc'])
        venue,year = next(((v,y) for v in VENUES for y in YEARS if slug in MAIN[v][y]),(None,None))
        if venue:
            volumes[proc['s']] = (venue,year,proc['toc'])
    part = part_of([p for p in proceedings if p['s'] in volumes])
    enrolled_from_volume = 0
    for row in part:
        key = row['s'].split('/rec/',1)[1]
        venue,year,toc = volumes[row['p']]
        if key not in by_key:
            enrolled_from_volume += 1
        p = by_key.setdefault(key, {'key':key,'title':row['title'],'book':row.get('book',''),
                          'count':int(row.get('count','0')),
                          'withdrawn':row.get('withdrawn','false') in ('true','1'),
                          'venue':venue,'year':year,'tocs':[],'dois':[]})
        assert p['venue'] == venue and p['year'] == year, p
        p.setdefault('volume_tocs',[])
        if toc not in p['volume_tocs']:
            p['volume_tocs'].append(toc)
        if row.get('doi') and row['doi'] not in p['dois']:
            p['dois'].append(row['doi'])
    inputs = sorted(by_key.values(),key=lambda p:(p['venue'],p['year'],p['key']))
    print('extra from part_of',enrolled_from_volume,'total distinct',len(inputs))
    seen = set()
    edm = json.loads((ROOT/'edm_tracks.json').read_text())
    for p in inputs:
        all_tocs = sorted(set(p['tocs'] + p.get('volume_tocs',[])))
        p['all_tocs'] = all_tocs
        hits = [label for label,pattern in PATTERNS.items() if pattern.search(normal(p['title']))]
        p['hits'] = hits
        p['narrow'] = bool(NARROW.intersection(hits))
        doi_ids = {url.lower().split('doi.org/',1)[-1].rstrip('/') for url in p['dois']}
        track = edm[str(p['year'])].get(norm(p['title'])) if p['venue']=='EDM' else None
        if track:
            p['official_track'] = track[1]
            p['official_url'] = track[3]
        if p['venue']=='EDM' and (not track or not track[2]):
            p['flag'] = 'other_track'
        elif not any(main_toc(x) in MAIN[p['venue']][p['year']] for x in all_tocs):
            p['flag'] = 'other_track'
        elif p['withdrawn']:
            p['flag'] = 'withdrawn'
        elif doi_ids.intersection(seen):
            p['flag'] = 'duplicate_doi'
        else:
            p['flag'] = 'candidate' if hits else 'no_title_match'
            seen.update(doi_ids)
    (ROOT/'screened.json').write_text(json.dumps(inputs,ensure_ascii=False))
    candidates = [p for p in inputs if p['flag']=='candidate']
    print('flags',Counter(p['flag'] for p in inputs),'narrow',sum(p['narrow'] for p in candidates))
    for p in candidates:
        if not p['narrow']:
            print(p['key'],p['title'],sep='\t')
    return candidates

if __name__ == '__main__':
    prepare()
