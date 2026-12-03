"""Publish measured coverage and contrasts across the mission's independent experiments."""
from collections import Counter
import gzip
import json
from runtime import engine,HERE
from factorial import BASE, SWAPS,build
from cat_sensitivity import main as mixtures

def get(name):
    return engine.load(HERE/f'{name}.json')

def main():
    mixtures()
    archives={}
    for store in sorted(HERE.glob('*-runs')):
        counts=Counter()
        seeds=set()
        for f in store.glob('*.json.gz'):
            with gzip.open(f) as stream:
                record=json.load(stream)
            assert record['engine_commit']==engine.LOCK['engine_commit']
            opts=record['request']['simOptions']
            seeds.add(int(opts['randomSeed']))
            counts[opts['iterations']]+=1
        archives[store.name]=dict(counts_by_iterations=counts,requests=counts.total(),
                                  iterations=sum(n*c for n,c in counts.items()),seeds=sorted(seeds))
    save=lambda name,data:engine.write(HERE/f'{name}.json',data)
    header=dict(schema_version=1,engine_commit=engine.LOCK['engine_commit'],patch=engine.LOCK['game_patch'])
    save('search-coverage',dict(**header,by_store=archives,total_simulated_iterations=sum(v['iterations'] for v in archives.values()),
        coverage_sources=['cat-coverage.json','bear-coverage.json','slot-coverage.json','pair-coverage.json','gear-universe.json'],
        includes='Suoritettujen erillisten koeasetelmien iteraatiot arkistoittain. Golden-ajot erikseen.',
        gaps=['Lähtövarusteet ja beam eivät kata kaikkia laillisia kokoonpanoja.', 'Kaikille item- ja suffix-varianteille ei ole live-saatavuutta tai proc-testiä.',
              'Loot-kilpailu, hinnat, aidot bossien damage-jaksot sekä vaihtuva hyökkäyskulma edellyttävät pelaajadataa.']))
    save('encounter-profiles',dict(**header,cat=get('cat-contexts'),bear=get('bear-contexts'),pair=get('pair-coverage')['contexts'],
         reference='Kunkin ajon request sisältää täsmälliset raid-, party- ja player-buffit, targetit sekä rotationin.'))
    save('talent-gear-synergies',dict(**header,cat=get('cat-findings'),bear=get('bear-findings'),factorial={s:get('factorial-'+s) for s in ('screen','confirm','holdout')},
        factorial_control_build=BASE,rank_transfers=SWAPS, design='factorial.py, matrix(): saman seedin 2×2-erotus tai kahden 2×2-erotuksen erotus. Tulosajot factorial-runs/.'))
    reach=[x for x in get('factorial-holdout')['rows'] if x['group']=='reach']
    save('respec-triggers',dict(**header,hit=dict(role='Cat',gear='candidate-no-pvp neck=15411',context='180 s, raid, rear',
        from_build=BASE,to_build=build('reach'),swap="Nature’s Reach 2/2 → 1/2, Thick Hide 0/3 → 1/3",metric='DPS säilytetyn Nature’s Reach -pisteen hyväksi',tested_points=reach,
        bracket_added_hit_rating=[max(x['added_hit_rating'] for x in reach if x['delta_dps']>x['ci95_halfwidth_dps']),min(x['added_hit_rating'] for x in reach if abs(x['delta_dps'])<1e-8)],
        criterion='Ala-arvolla havaittu hyöty, yläarvolla identtinen DPS-otos. Tarkkaa rajaa pisteiden välissä ei mitattu.'),
        context_mixtures=get('cat-mixtures'),conditional_swaps=get('cat-findings')))
if __name__=='__main__':main()
