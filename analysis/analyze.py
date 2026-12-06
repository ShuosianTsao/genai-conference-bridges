"""Build author and venue networks and export the research data."""
import csv
import json
import math
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import igraph as ig

from retrieve import ROOT, SOURCE_TIME, VENUES, YEARS

KEEP = {'narrow','extended','manual_include'}
PAIR_ORDER = list(combinations(VENUES,2))

def write_csv(file, columns, rows):
    with file.open('w',encoding='utf-8-sig',newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        writer.writerows(rows)

def build(papers, bylines, centrality=False):
    authored = defaultdict(list)
    venues = defaultdict(set)
    weights = Counter()
    edge_venues = defaultdict(set)
    neighbors = defaultdict(dict)
    for paper in papers:
        v = paper['venue']
        key = paper['key']
        ids = sorted(bylines[key])
        for pid in ids:
            authored[pid].append(key)
            venues[pid].add(v)
        for a,b in combinations(ids,2):
            weights[a,b] += 1
            edge_venues[a,b].add(v)
    for (a,b), tags in edge_venues.items():
        neighbors[a][b] = tags
        neighbors[b][a] = tags
    pairs = {'–'.join((a,b)):sum({a,b} <= tags for tags in venues.values())
             for a,b in PAIR_ORDER}
    pair_count = {pid:math.comb(len(tags),2) for pid,tags in venues.items()}
    nonzero = sorted((n for n in pair_count.values() if n), reverse=True)
    total = sum(nonzero)
    assert total == sum(pairs.values())
    counts = Counter(len(tags) for tags in venues.values())
    summary = {
        'papers':len(papers), 'authors':len(venues),'cross':len(nonzero), 'edge_count':len(weights),
        'links':total, 'pairs':pairs,'venue_degree':[counts[k] for k in range(1,5)],
        'top5':sum(nonzero[:5]),'top10':sum(nonzero[:10]),
        'venue_counts':{v:sum(p['venue']==v for p in papers) for v in VENUES},
    }
    wedges = {}
    examples = {}
    for pid,n in pair_count.items():
        partners = neighbors[pid]
        crossings = []
        if n:
            for a,b in combinations(sorted(partners),2):
                if not partners[a].intersection(partners[b]) and b not in neighbors[a]:
                    crossings.append((a,b))
        wedges[pid] = len(crossings)
        if crossings:
            examples[pid] = crossings
    order = sorted(wedges, key=lambda pid: (-wedges[pid], pid))
    summary['wedge_total'] = sum(wedges.values())
    summary['wedge_top10'] = sum(wedges[pid] for pid in order[:10])
    summary['leader'] = order[0]
    summary['max_wedge'] = wedges[order[0]]
    summary['author_counts'] = {v:sum(v in group for group in venues.values()) for v in VENUES}
    summary['overlap'] = {}
    for v1,v2 in PAIR_ORDER:
        key = '–'.join((v1,v2))
        union = summary['author_counts'][v1] + summary['author_counts'][v2] - pairs[key]
        summary['overlap'][key] = {'union':union, 'jaccard':pairs[key] / union if union else None}
    if not centrality:
        return summary
    nodes = sorted(authored)
    indices = {name:i for i,name in enumerate(nodes)}
    graph = ig.Graph(n=len(nodes),edges=[(indices[a],indices[b]) for a,b in weights],directed=False)
    distances = [1/w for w in weights.values()]
    denom = math.comb(len(nodes)-1,2)
    bc = dict(zip(nodes,(value/denom for value in graph.betweenness(weights=distances))))
    components = graph.connected_components()
    summary['components'] = len(components)
    summary['largest_component'] = max(components.sizes())
    summary['isolates'] = sum(degree==0 for degree in graph.degree())
    return summary,authored,venues,weights,edge_venues,neighbors,pair_count,bc,wedges,examples

def main():
    raw = json.loads((ROOT/'decisions.json').read_text())
    identities = json.loads((ROOT/'byline.json').read_text())
    papers = [p for p in raw if p['decision'] in KEEP]
    bylines = defaultdict(set)
    names = {}
    for row in identities:
        key = row['s'].split('/rec/',1)[1]
        pid = row['author'].split('/pid/',1)[1]
        bylines[key].add(pid)
        names.setdefault(pid,row.get('name',pid))
    discrepancies = [[p['key'],p['count'],len(bylines[p['key']])] for p in papers
                     if len(bylines[p['key']])!=p['count']]
    missing = [p['key'] for p in papers if not bylines[p['key']]]
    papers = [p for p in papers if bylines[p['key']]]
    print('discrepancies',len(discrepancies),'no PID',len(missing),'no names',sum(p==n for p,n in names.items()),flush=True)
    summary,authored,venues,weights,edge_venues,neighbors,pair_count,bc,wedges,examples = build(papers,bylines,True)
    summary['narrow'] = build([p for p in papers if p['decision']=='narrow'],bylines)
    summary['pre_2026'] = build([p for p in papers if p['year']<2026],bylines)
    for setting in (summary, summary['narrow'], summary['pre_2026']):
        setting['leader_name'] = names[setting['leader']]
    if discrepancies or missing:
        raise ValueError('Incomplete DBLP author identifiers, check byline.json')
    summary['decisions'] = dict(Counter(p['decision'] for p in raw))
    summary['retrieved'] = SOURCE_TIME
    summary['missing'] = len(missing)
    summary['discrepancies'] = len(discrepancies)
    summary['duplicate_display_names'] = sum(n>1 for n in Counter(names.values()).values())
    summary['coverage'] = [{'venue':v,'year':y,
                           'all':sum(p['year']==y and p['venue']==v for p in raw),
                           'main':sum(p['year']==y and p['venue']==v and p['decision']!='other_track' for p in raw),
                           'keep':sum(p['year']==y and p['venue']==v for p in papers)}
                          for v in VENUES for y in YEARS]
    # Bridge ranking prioritizes venues, then open cross-venue triples and paper count.
    rank = sorted(authored,key=lambda pid:(-pair_count[pid],-wedges[pid],-len(authored[pid]),names[pid].casefold(),pid))
    cross = [pid for pid in rank if pair_count[pid]]
    all_wedges = sorted(cross,key=lambda pid:(-wedges[pid],-pair_count[pid],-len(authored[pid]),pid))
    all_bc = sorted(authored,key=lambda pid:(-bc[pid],pid))
    summary['positive_wedge_authors'] = sum(wedges[pid]>0 for pid in cross)
    summary['wedge_top5'] = sum(wedges[pid] for pid in all_wedges[:5])
    summary['cross_in_top10_bc'] = sum(pair_count[pid]>0 for pid in all_bc[:10])
    summary['top_bc'] = [{'name':names[pid], 'pid':pid,'bc':bc[pid], 'venues':sorted(venues[pid])}
                         for pid in all_bc[:10]]
    report_authors = [{
        'pid':pid,'name':names[pid],'venues':sorted(venues[pid]), 'pair':pair_count[pid],
        'wedge':wedges[pid],'bc':bc[pid], 'count':len(authored[pid]),'papers':authored[pid],
    } for pid in cross]
    # Select two open triples without overlap for a legible local example.
    ego_id = all_wedges[0]
    sample = []
    for a,b in examples[ego_id]:
        if a in sample or b in sample:
            continue
        if any(b == alter or a == alter for alter in sample):
            continue
        sample.extend((a,b))
        if len(sample)==4:
            break
    alters = [{'pid':pid,'name':names[pid],'venues':sorted(neighbors[ego_id][pid]),
               'papers':sorted(set(authored[pid]) & set(authored[ego_id]))}
              for pid in sample]
    shown_edges = [[a,b,weights[a,b]] for a,b in combinations(sorted(sample+[ego_id]),2) if (a,b) in weights]
    summary['ego'] = {'pid':ego_id,'name':names[ego_id],'venues':sorted(venues[ego_id]),
                      'wedge':wedges[ego_id],'alters':alters,'edges':shown_edges}
    wanted = {key for a in report_authors for key in a['papers']}
    report_papers = {p['key']:{'title':p['title'],'venue':p['venue'],'year':p['year'],
                               'url':p.get('official_url') or (p['dois'][0] if p['dois'] else 'https://dblp.org/rec/'+p['key'])}
                     for p in papers if p['key'] in wanted}
    assert len(report_papers)==len(wanted)
    audit = ROOT/'analysis_data'
    audit.mkdir(exist_ok=True)
    write_csv(audit/'paper_screening.csv',
              ['Key','Venue','Year','Title','Proceedings','OfficialTrack','OfficialURL','DOI','CreatorCount','KeywordGroups','Decision','Reason'],
              ([p['key'],p['venue'],p['year'],p['title'],' | '.join(p['all_tocs']),p.get('official_track',''),p.get('official_url',''),' | '.join(p['dois']),
                p['count'],' | '.join(p['hits']),p['decision'] if p['key'] not in missing else 'no_pid',p['reason']]
               for p in raw))
    write_csv(audit/'paper_author.csv',['PaperKey','PID','Label','Venue','Year'],
              ([p['key'],pid,names[pid],p['venue'],p['year']] for p in papers for pid in sorted(bylines[p['key']])))
    write_csv(audit/'gephi_nodes.csv',['Id','Label','Venues','VenueCount','VenuePairs','PaperCount','Degree',
                                     'WeightedDegree','Betweenness','OpenCrossVenueWedges'],
              ([pid,names[pid],' | '.join(sorted(venues[pid])),len(venues[pid]),pair_count[pid],len(authored[pid]),
                len(neighbors[pid]),sum(weights[tuple(sorted((pid,b)))] for b in neighbors[pid]),bc[pid],wedges[pid]]
               for pid in rank))
    write_csv(audit/'gephi_edges.csv',['Source','Target','Type','Weight','Venues'],
              ([a,b,'Undirected',w,' | '.join(sorted(edge_venues[a,b]))] for (a,b),w in sorted(weights.items())))
    write_csv(audit/'venue_pairs.csv',['VenuePair','SharedAuthors','UniqueAuthors','Jaccard'],
              ([pair,n,summary['overlap'][pair]['union'],summary['overlap'][pair]['jaccard']]
               for pair,n in summary['pairs'].items()))
    write_csv(audit/'creator_count_check.csv',['PaperKey','DBLPCreatorCount','ObservedDistinctPIDCount'],discrepancies)
    (audit/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
    (ROOT/'report_data.json').write_text(json.dumps({'summary':summary,'authors':report_authors,'papers':report_papers},
                                                    ensure_ascii=False,separators=(',',':')))
    print(json.dumps({k:v for k,v in summary.items() if k not in ('coverage','top_bc')},ensure_ascii=False,indent=2),flush=True)
    print('Top pairs',[(names[pid],pid,sorted(venues[pid]),pair_count[pid],wedges[pid]) for pid in cross[:12]])
    print('Top wedges',[(names[pid],pid,sorted(venues[pid]),wedges[pid]) for pid in all_wedges[:10]])

if __name__=='__main__':
    main()
