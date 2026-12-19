# SPDX-License-Identifier: Apache-2.0
"""Replay study grouping, review decisions and maintenance tracing without network requests."""
from collections import Counter,defaultdict
from datetime import datetime,UTC
from itertools import combinations
from pathlib import Path
import csv
import io
import json
import sys
from scripts.original_pilot import groups,check_split

BASE=Path(__file__).resolve().parent
def read(k):return json.loads((BASE/'inputs'/(k+'.json')).read_text())
def utc(x):return datetime.fromisoformat(x).timestamp()
def iso(x):return datetime.fromtimestamp(x,UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
def table(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()
def require(test,note):
    if not test:
        raise ValueError(note)

def trace(data):
    # Ascending hunk traversal. Carry forward the offset from preceding edits.
    starts={row[3] for row in data['indices']}
    live=defaultdict(dict)
    hit=defaultdict(Counter)
    added=Counter()
    for sha,_,_,blocks in data['history']:
        for path,changes in blocks:
            shift=0
            for a,n,b,k in changes:
                first=(a if n else a+1)+shift
                require(first==(b if k else b+1),'misaligned hunk')
                new={}
                for pos,origin in live[path].items():
                    if pos<first:
                        new[pos]=origin
                    elif pos<first+n:
                        hit[origin][sha]+=1
                    else:
                        new[pos+k-n]=origin
                if sha in starts:
                    for pos in range(first,first+k):
                        new[pos]=sha
                    added[sha]+=k
                live[path]=new
                shift+=k-n
    return added,hit

def run():
    reviews=read('readings')
    projects=['repository-standards','click','jq']
    ids={}
    allrows=[]
    checks=[]
    links=[]
    edits=[]
    cohorts=[]
    by_pair={}
    for d in projects:
        data=read(d)
        ids[d]=set(data['ids'])
        url='https://github.com/'+data['name']
        if data['eligible']:
            candidates=sorted(data['eligible'],key=lambda t:(utc(t[1]),t[0]))
            require(len(candidates)==len({n for n,_ in candidates}),"duplicate PRs")
            require({(n,s) for n,h,s,_ in data['indices']}==set(map(tuple,candidates[:10])),'selection drift')
        history=data['history']
        dates=[time for _,time,_,_ in history]
        require(dates==sorted(dates),'nonmonotone history')
        positions={sha:i for i,(sha,*_) in enumerate(history)}
        added,hit=trace(data)
        checked={(n,h):(begin,end) for n,h,begin,end in data['check']}
        for n,h,t,s in data['indices']:
            first=utc(t)
            end=first+h*86400
            files=set(history[positions[s]][2])
            later=[(key,when,paths) for key,when,paths,_ in history[positions[s]+1:] if first<when<=end]
            shared=[key for key,when,paths in later if files.intersection(paths)]
            ref=sorted(set(num for num,date in data['events'][str(n)] if first<utc(date)<=end))
            affected=[(key,when,hit[s][key]) for key,when,paths in later if hit[s][key]]
            before,after=checked[n,h]
            require(added[s]==before and sum(row[2] for row in affected)==before-after,'blame reconciliation failed')
            for key,when,qty in affected:
                edits.append(dict(repo=d,index=n,days=h,commit=key,utc=iso(when),introduced_lines_removed_or_replaced=qty,source=url+'/commit/'+key))
            tag='line_edit' if affected else ('no_added_lines' if not before else 'same_path_only' if shared else 'no_matching_path')
            evidence=[]
            for i,repo,num,other,initial,second,decision,reason,sha in reviews['maintenance']:
                if repo!=d or n!=num or sha not in shared:
                    continue
                evidence.append((i,decision))
                by_pair[i]=dict(example=i,repo=d,index=n,followup=other,first_call=initial,second_call=second,
                  reading=decision,changed_original_lines=hit[s][sha],reason=reason,index_url=f'{url}/pull/{n}',evidence=url+'/commit/'+sha)
            finding='corrective_evidence' if any(v=='corrective' for k,v in evidence) else 'unknown'
            allrows.append(dict(repo=d,index=n,days=h,merge=t,window_end=iso(end),subsequent_commits=len(later),
              same_path_commits=len(shared),reference_prs=len(ref),reference_numbers=' '.join(f'#{number}' for number in ref),added_lines=before,
              original_lines_retained=after,line_edit_commits=len(affected),screen=tag,example_ids=' '.join(k for k,v in evidence),
              functional_followup=finding,independent_decision='pending',source=f'{url}/pull/{n}',
              first_edit=url+'/commit/'+affected[0][0] if affected else '',index_sha=s,end_sha=later[-1][0] if later else s))
        for h in (30,90):
            r=[x for x in allrows if x['repo']==d and x['days']==h]
            changed=[x for x in r if x['line_edit_commits']]
            cohorts.append(dict(repo=d,days=h,observations=len(r),with_reference=sum(bool(x['reference_prs']) for x in r),
                same_path=sum(bool(x['same_path_commits']) for x in r),added_lines_evaluable=sum(bool(x['added_lines']) for x in r),
                later_line_edit=len(changed),with_both=sum(bool(x['reference_prs']) for x in changed),
                edited_without_reference=sum(not x['reference_prs'] for x in changed)))
    for a,b in combinations(projects,2):
        common=len(ids[a]&ids[b])
        require(not common,'git histories intersect')
        checks.append(dict(left=a,right=b,commits_left=len(ids[a]),commits_right=len(ids[b]),shared_commits=common))
    decisions=read('commit-reading')
    require(set(decisions)=={r['commit'] for r in edits},'unreviewed line change')
    for e in edits:
        key,reading=decisions[e['commit']]
        e.update(followup_id=key,screening_reading=reading)
    digest=[]
    for sha,(key,reading) in decisions.items():
        affected=[row for row in edits if row['commit']==sha]
        digest.append(dict(repo=affected[0]['repo'],later_id=key,source=affected[0]['source'],
           affected_index_prs=' '.join(map(str,sorted(set(a['index'] for a in affected)))),
           horizons=' '.join(map(str,sorted(set(a['days'] for a in affected)))),screening_reading=reading))
    for case in allrows:
        categories={e['screening_reading'] for e in edits if (e['repo'],e['index'],e['days'])==(case['repo'],case['index'],case['days'])}
        case['commit_categories']=' | '.join(sorted(categories))
        case['review_priority']='same_problem_check' if 'same_scope_correction' in categories else 'resolve_attribution' if 'unclear' in categories else 'inspect_deletions' if not case['added_lines'] else 'standard'
    require(len(by_pair)==9,'follow-up pair missing')
    require(len({(r['repo'],r['index'],r['days']) for r in allrows})==106,'queue length')
    studies=read('studies')
    prior=[dict(pmid=p,parents=parents) for p,parents in [('28601268',['NCT01864200']),('31834923',['NCT01864200']),
       ('31482319',['NCT01864200']),('25975429',['NCT01651299']),('30835744',['NCT01864200','NCT01651299'])]]
    ext=[dict(pmid=s['pmid'],parents=[s['group']]) for s in studies.values()]
    grouped=groups(prior+ext)
    training={x['pmid']:'development' for x in prior}
    strict=[k for k,s in studies.items() if s['calendar']]
    require(strict==['D','E','F'],'cohort admission drift')
    allocation={**training,**{studies[k]['pmid']:'external-'+k for k in strict}}
    check_split(grouped,allocation)
    # Challenge one held-out family with a report from the same family relabelled.
    falsifications=[]
    for a,b in [('A','B'),('28601268','25975429'),('D','E'),('D','F'),('E','F')]:
        x,y=[studies[k]['pmid'] if k in studies else k for k in [a,b]]
        try:
            check_split(grouped,{x:'left',y:'right'})
        except ValueError:
            result='reject'
        else:
            result='allow'
        falsifications.append(dict(left=x,right=y,partition_check=result))
    require([q['partition_check'] for q in falsifications]==['reject','reject','allow','allow','allow'],'split test')
    for pair,before in reviews['brief_pairs'].items():
        a,b=pair
        result='shared' if grouped[studies[a]['pmid']]==grouped[studies[b]['pmid']] else 'distinct' if a in strict and b in strict else 'hold'
        links.append(dict(pair=pair,pmid_left=studies[a]['pmid'],pmid_right=studies[b]['pmid'],
                    brief_workbench=before,full_source=result,reason='matched sampling and explicit citation' if result=='shared' else
                    'distinct sampling frames and verified dates' if result=='distinct' else 'calendar unresolved for one or both sources'))
    rows=[dict(key=k,**s,role=('supplementary' if k=='F' else 'primary_external' if k in strict else 'hold')) for k,s in studies.items()]
    queue=[{k:x[k]for k in ('repo','index','days','merge','window_end','source','index_sha','end_sha')}|
          dict(reviewer='',date='',event='',evidence='',decision='',reason='') for x in allrows]
    return {'commit-review.csv':table(digest),'maintenance.csv':table(allrows),'counts.csv':table(cohorts),'line-edits.csv':table(edits),
            'maintenance-pairs.csv':table([by_pair[k] for k in sorted(by_pair)]),'git-groups.csv':table(checks),
            'studies.csv':table(rows),'clinical-pairs.csv':table(links),'split-tests.csv':table(falsifications),
            'unlabelled-review.csv':table(queue)}

if __name__=='__main__':
    for name,value in run().items():
        file=BASE/('review' if name.startswith('unlabelled') else 'results')/name
        if sys.argv[1:]==['--build']:
            with file.open('x') as stream:
                stream.write(value)
        else:
            require(file.read_bytes()==value.encode(),'replay mismatch for '+name)
        print('OK',name)
