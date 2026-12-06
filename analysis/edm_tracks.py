"""Match EDM's combined-volume DBLP records to track sections in official proceedings."""
import json
import re
from collections import Counter
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from retrieve import ROOT

def norm(title):
    return ''.join(ch for ch in title.casefold() if ch.isalnum())

def collect():
    folder = ROOT/'edm_sources'
    folder.mkdir(exist_ok=True)
    result = {}
    for y in range(2022,2027):
        file = folder/f'{y}.html'
        base = f'https://educationaldatamining.org/EDM{y}/proceedings/'
        if not file.exists():
            response = requests.get(base,timeout=30)
            response.raise_for_status()
            file.write_bytes(response.content)
        soup = BeautifulSoup(file.read_bytes(),'html.parser')
        found = {}
        for a in soup.select('a.title-link'):
            title = a.get_text(' ',strip=True)
            heading = a.find_previous('h2')
            section = heading.get_text(' ',strip=True) if heading else ''
            href = a['href']
            # URL mirrors the main track for editions using "long" and "full" interchangeably.
            is_main = section in ('Full Papers','Short Papers') or bool(
                re.search(r'EDM[.-](?:long|full|short)(?:-papers)?[.-]',href,re.I))
            found[norm(title)] = [title,section,is_main,urljoin(base,href)]
        result[str(y)] = found
        print(y,len(found),Counter(record[1] for record in found.values()),flush=True)
    (ROOT/'edm_tracks.json').write_text(json.dumps(result,ensure_ascii=False))
    return result

if __name__=='__main__':
    lookup = collect()
    catalogue = json.loads((ROOT/'catalogue.json').read_text())
    for p in catalogue:
        if p['venue']=='EDM' and norm(p['title']) not in lookup[str(p['year'])]:
            print('UNMATCHED',p['key'],p['title'])
