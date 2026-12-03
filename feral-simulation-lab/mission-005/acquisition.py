"""Lukittujen finalistien hankintarajat, dungeonit ja kahden roolin yhteiset esineet."""
from collections import Counter, defaultdict
from functools import lru_cache
import gzip
import json
import math
from pathlib import Path
import statistics

from acquisition_cost import HERE, TIER, read, save

SLOTS = ('head','neck','shoulder','back','chest','wrist','hands','waist','legs','feet','ring1','ring2','trinket1','trinket2','weapon','off_hand','relic')
TIER_STAGE = dict(wrist=1,waist=2,hands=2,feet=3,legs=3,shoulder=3,head=4,chest=4)
BEAR_LIMITS = dict(min_physical_ehp=23000, max_dtps_upper=600, max_tmi_upper=12, max_death_upper=.001)
CURRENCY = {272396:100,272408:75}
ALLOWED = {'default','darkmoon','reputation'}


def get_universe():
    return {i['id']:i for i in read('gear-universe.json')['items']}


def effort(gear, universe):
    counts=Counter()
    stage=0
    sources={}
    for slot,it in zip(SLOTS,gear['items'],strict=True):
        if not it: continue
        row=universe[it['id']]
        routes={r['category'] for r in row['routes'] if r['status'] in ALLOWED}
        if 't0_5' in routes:
            stage=max(stage,TIER_STAGE[slot])
        # Preserve alternatives. A filter may use any admitted route per item.
        sources[slot]=sorted(routes)
        if 't0_5' in routes: counts['t0_5_pieces']+=1
        if routes=={'darkmoon'}: counts['event_slots']+=1
        if 'crafted' in routes: counts['crafted_slots']+=1
        if 'dungeon_currency' in routes: counts['currency_slots']+=1
        if 'dungeon' in routes: counts['loot_slots']+=1
        if row['pool']=='reputation': counts['rep_slots']+=1
        if not routes: counts['unresolved_slots']+=1
    counts['chain_stage']=stage
    counts['self_craft_professions'] = len({it['id'] for it in gear['items'] if it.get('id') in {250619,220606}})
    return dict(counts), sources


def admits(sources, allowed):
    return bool(sources) and all(allowed.intersection(routes) for routes in sources.values())


def selectable(profile, rule):
    costs,source=profile['effort'],profile['item_route_categories']
    if costs.get('unresolved_slots'):return False
    if rule=='no_darkmoon':return all(set(x)-{'darkmoon'} for x in source.values())
    if rule=='no_t0_5':return all(set(x)-{'t0_5'} for x in source.values())
    if rule=='no_expensive_craft':return all(set(x)-{'crafted','boe'} for x in source.values())
    if rule=='dungeon':return admits(source,{'dungeon'})
    if rule in ('dungeon_quest','quest_priority'):return admits(source,{'dungeon','quest'})
    if rule=='default_pool':return all(set(x)-{'darkmoon','reputation'} for x in source.values())
    return True


def short(row):
    return {k:v for k,v in row.items() if not k.startswith('_')}


def catalog(row,universe):
    row['effort'],row['item_route_categories']=effort(row['gear'],universe)
    row['item_names']=[None if not it else universe[it['id']]['name'] for it in row['gear']['items']]
    return row


def cat_rows(u):
    ctx=read('cat-bis.json')['contexts']['raid-rear-180']
    return [catalog(dict(id=r['id'],family=r['family'],gear=r['gear'],talents=r['build'],apl=r['apl'],
                         confirm=r['confirmation'],holdout=r['holdout'],role='cat'),u) for r in ctx['candidates']]


def bear_rows(u):
    rows=[r for r in read('bear-bis.json')['profiles'] if r['context']=='raid-mt']
    a={r['configuration']:r for r in rows if r['stage']=='confirm'}
    result=[]
    for r in rows:
        key=r['configuration']
        if r['stage']!='holdout' or key not in a:continue
        row=catalog(dict(id=key,family=r['family'],gear=r['equipment'],talents=r['talents'],apl=r['apl'],role='bear'),u)
        for label,trial in [('confirm',a[key]),('holdout',r)]:
            row[label]=dict(**trial['metrics'],mean=trial['metrics']['tps'],seed=int(trial['seed']),iterations=trial['iterations'],run=trial['run'])
        result.append(row)
    return result


@lru_cache(maxsize=32)
def samples(role,run,archive):
    with gzip.open(HERE/(archive or role+'-runs')/(run+'.json.gz'),'rt') as f:rec=json.load(f)
    if role=='cat' and 'samples' in rec:return rec['samples']
    if role=='cat':return rec['all_values'][rec['result']['raidMetrics']['parties'][0]['players'][0]['dps']['allValues']['samples']]
    ref=rec['result']['raidMetrics']['parties'][0]['players'][0]['threat']['allValues']['samples']
    return rec['all_values'][ref]


def passes_survival(metrics, z):
    p=metrics['death_probability']
    den=1+z*z/metrics['iterations']
    n=metrics['iterations']
    death_upper=(p+z*z/(2*n)+z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/den
    return (metrics['landed_physical_ehp']>=BEAR_LIMITS['min_physical_ehp']
        and metrics['dtps']+z/1.96*metrics['dtps_ci95_half']<=BEAR_LIMITS['max_dtps_upper']
        and metrics['tmi']+z/1.96*metrics['tmi_ci95_half']<=BEAR_LIMITS['max_tmi_upper']
        and death_upper<=BEAR_LIMITS['max_death_upper'])


def margin(row,ref,threshold,z):
    a,b=row['holdout'],ref['holdout']
    assert (a['seed'],a['iterations'])==(b['seed'],b['iterations'])
    x,y=samples(row['role'],a['run'],row.get('archive')),samples(ref['role'],b['run'],ref.get('archive'))
    d=[v-w*threshold for v,w in zip(x,y,strict=True)]
    assert len(d)==a['iterations']
    m=statistics.fmean(d)
    return dict(ratio=a['mean']/b['mean'],threshold=threshold,
                mean_margin=m,simultaneous_lower_margin=m-z*statistics.stdev(d)/math.sqrt(len(d)))


def cheapest_front(rows):
    # Partial order on distinct acquisition gates; numeric gold unknown.
    keys=('event_slots','chain_stage','crafted_slots','currency_slots','loot_slots','rep_slots','self_craft_professions')
    def dominates(a,b):
        x=[a['effort'].get(k,0) for k in keys]
        y=[b['effort'].get(k,0) for k in keys]
        return x!=y and all(i<=j for i,j in zip(x,y))
    return [b for b in rows if not any(dominates(a,b) for a in rows)]


def role_smart(role, rows):
    z=statistics.NormalDist().inv_cdf(1-.05/(len(rows)*(9 if role=='bear' else 3)))
    for r in rows:
        r['within_survival_envelope']=(role=='cat' or all(passes_survival(r[k],z) for k in ('confirm','holdout')))
    refset=[r for r in rows if selectable(r,'any') and (role=='cat' or passes_survival(r['confirm'],z))]
    feasible=[r for r in refset if r['within_survival_envelope']]
    feasible.sort(key=lambda r:(-r['confirm']['mean'],r['id']))
    if not feasible:
        return dict(status='no_qualified_candidate',profiles=list(map(short,rows)))
    ref=max(refset,key=lambda r:r['confirm']['mean'])
    if ref not in feasible:
        return dict(status='reference_failed_holdout',profiles=list(map(short,rows)))
    restricted={}
    for rule in ('default_pool','no_darkmoon','no_t0_5','no_expensive_craft','dungeon','dungeon_quest','quest_priority'):
        avail=[r for r in feasible if selectable(r,rule)]
        if rule=='quest_priority':
            avail.sort(key=lambda r:(-sum('quest' in cats for cats in r['item_route_categories'].values()),-r['confirm']['mean'],r['id']))
        screened=[r['id'] for r in rows if selectable(r,rule)]
        restricted[rule]=dict(winner=avail[0]['id'] if avail else None,eligible_validated=len(avail),
                              source_eligible_ids=screened,
                              status='validated' if avail else 'no_qualified_finalist')
    tiers={}
    for t in (.99,.98,.95):
        comparisons={r['id']:margin(r,ref,t,z) for r in feasible}
        passers=[r for r in feasible if comparisons[r['id']]['simultaneous_lower_margin']>=0]
        frontier=cheapest_front(passers)
        tiers[str(round(t*100))]=dict(frontier_ids=[r['id'] for r in frontier],qualifying_ids=[r['id'] for r in passers],
                    first_by_confirmation_within_frontier=frontier[0]['id'] if frontier else None,
                    thresholds_by_id=comparisons)
    return dict(context='raid-rear-180' if role=='cat' else 'raid-mt',role=role,
                reference_id=ref['id'],maximum_within_safety_envelope=ref['id'] if role=='bear' else None,
                max_unrestricted_confirm_id=max(rows,key=lambda x:x['confirm']['mean'])['id'],
                simultaneous_normal_z=z,tiers=tiers,restricted=restricted,profiles=list(map(short,rows)))


def roadmaps(cat,bear,u):
    goals=defaultdict(set)
    for role,block in [('cat',cat),('bear',bear)]:
        ids={block.get('reference_id')}
        for tier in block.get('tiers',{}).values():ids.update(tier['frontier_ids'])
        for rule in block.get('restricted',{}).values():ids.add(rule['winner'])
        for r in block['profiles']:
            if r['id'] in ids:
                for it in r['gear']['items']:
                    if it: goals[it['id']].add(role)
    zones=defaultdict(list)
    for i,roles in goals.items():
        row=u[i]
        for r in row['routes']:
            if r['status'] not in ALLOWED: continue
            if r['category'] not in {'dungeon','quest'}: continue
            route=next(iter(r['source'].values()))
            zid=route.get('zoneId')
            if not zid or (r['category']=='quest' and zid not in {1583,1584,2557,2057,2017,2100,16554}):continue
            zone=r['zone_name'] or str(zid)
            entry=dict(item_id=i,name=row['name'],roles=sorted(roles),category=r['category'],
                       boss=r.get('npc_name') or route.get('otherName'),quest=route.get('name') if r['category']=='quest' else None)
            if entry not in zones[zone]:zones[zone].append(entry)
    nodes=[dict(dungeon=z,unique_targets=len({r['item_id'] for r in items}),targets=items) for z,items in zones.items()]
    return sorted(nodes,key=lambda v:(-v['unique_targets'],v['dungeon']))


def main():
    u=get_universe()
    lock=read('ENGINE_LOCK.json')
    common=dict(schema_version=1,engine_commit=lock['engine_commit'],patch=lock['game_patch'])
    role_rows={'cat':cat_rows(u),'bear':bear_rows(u)}
    for r in read('dungeon-only-trials.json')['profiles']:
        role_rows[r['role']].append(catalog(r,u))
    cat,bear=role_smart('cat',role_rows['cat']),role_smart('bear',role_rows['bear'])
    save('smart-bis.json',dict(**common,cat=cat,bear=bear,bear_survival_limits=BEAR_LIMITS,
          selection='Lähderajaus koskee puettavia esineitä. Ulkopuolinen enchant-palvelu on sallittu. Vahvistuksen paras 20k ehdokas on nimittäjä. Holdoutin paritettu marginaali = oma DPS/TPS − tavoite × referenssi. Yksisuuntainen 95 % alaraja käyttää Bonferroni-korjausta roolin vaihtoehdoille ja rajoille. Bear läpäisee EH-, DTPS-, TMI- ja kuolemarajat molemmilla seedeillä. Rajoissa ei ole live-turvallisuusmerkitystä.',
          effort_policy='Kaikki hankintapiirteiltään dominoimattomat läpäisijät. Vaiva-akseleita ovat tapahtuma-, currency-, drop-, craft- ja reputation-slotit sekä pisin T0.5-etappi ja tunnetut BoP-craftien omat professionit. Tulos ei ole aika- tai rahamittaus. Järjestys saman rajan läpäisseillä seuraa erillistä DPS/TPS-vahvistusta.',
          restricted_rules=dict(no_expensive_craft='Ei crafted-only- tai pelkän BoE/AH-lähteen esineitä. Konservatiivinen osajoukko, koska realm-kohtaista kalliin hintarajaa ei ole.',
              dungeon='Jokaiselle esineelle dungeon drop -lähde.',dungeon_quest='Dungeon drop tai quest reward, myös ulkoalueiden questketjut. T0.5-erikoisketju omana lähteenään.',
              quest_priority='Dungeon- ja quest-ehdokkaista se kokonaisuus, jossa on eniten questina saatavia slotteja. Tasatilanteessa DPS/TPS ratkaisee.',
              no_t0_5='Ei T0.5-vaatekappaleita. Esimerkiksi Lord Valthalak edellyttää ryhmän summon-pääsyä.',default_pool='Ei erillistä Darkmoon- tai PvE reputation -hankintalähdettä.')))
    c=next(r for r in cat['profiles'] if r['id']==cat['reference_id'])
    b=next(r for r in bear['profiles'] if r['id']==bear['reference_id'])
    overlap=[]
    for slot,ci,bi in zip(SLOTS,c['gear']['items'],b['gear']['items'],strict=True):
        if not(ci and bi):continue
        overlap.append(dict(slot=slot,cat=ci,bear=bi,same_item_spec=ci==bi,
                    same_item_id=ci['id']==bi['id'],action=('share_one' if ci==bi else 'keep_role_specific'),
                    duplicates_allowed=None))
    trials=read('shared-item-trials.json')
    dual=[]
    for name in sorted({t['option'] for t in trials['records']} - {'control'}):
        rs={r['role']:r for r in trials['records'] if r['option']==name and r['trial']=='holdout'}
        dual.append(dict(option=name,shared_equipment=rs['cat']['item_spec'],cat=rs['cat'],bear=rs['bear']))
    save('dual-spec-progression.json',dict(**common,cat_reference_id=c['id'],bear_reference_id=b['id'],slots=overlap,
            practical_path=[
            dict(action='In Dreams → Mark of Fordring',item=15411,when='Jos haluat välttää Faire-odotuksen ja 1 200 ticketiä, vertaa Markia ja Pendantia mitatulla gearillasi.',trial='mark-common',quest_id=5944),
            dict(action='Dire Maul → Bonecrusher',item=18420,when='Säilytä quest reward Catille ja uhkapainotteiselle Bearille. Impact ja Agility on testattu samassa aseessa ja koko gearissa. Valitse yksi enchant ensimmäiseen kappaleeseen.',trials=['bonecrusher-impact','bonecrusher-agility']),
            dict(action='Dire Maul Tribute → Unyielding Maul',item=18531,when='Säilytä suojaisaan tankkaukseen Unyielding Maul + Recovery. Lue Bonecrusherin TPS-hyöty sekä DTPS- ja TMI-haitta Bearin kontrollia vasten.',trial='bonecrusher-impact'),
            dict(action='Darkmoon Faire → Amulet of the Darkmoon',item=19491,when='Cat-hyöty hinnoitellaan vasta realm- ja varastotiedolla. Bearille mittaa sama kaulakoru Horn of Ve’hanin tilalla.',trial='darkmoon-common',cost_model='acquisition-cost-model.json')],
            measured_shared_items=dual,design='Parivertailu samasta itemistä ja enchantista molempien roolien lukituilla hankintakontrolleilla. Koko gear ja APL löytyvät acquisition-runs-tiedostojen request-osiosta. Katso shared-item-trials.json myös toiselle 20k seedille. Eri rollin tai enchantin itemit pidetään erillisinä. Quest-esineen toista kappaletta ei oleteta saatavaksi.',
            use='Valitse ensin roolin tavoite smart-bis.json-tiedostosta. Pidä yhteinen item osana kumpaakin loadoutia, jos holdoutin roolikohtaiset muutokset mahtuvat omiin rajoihin. Eri enchantin vaihtoehto samaan Bonecrusheriin vaatii uudelleenenchanttauksen tai eri aseen.'))
    save('dungeon-roadmap.json',dict(**common,scope='Lukitun maksimin, Smart-rajojen ja hankintarajausten finalistien dungeon- ja dungeon quest -lähteet. Järjestys mitattuihin varustekokonaisuuksiin kelpaavien uniikkien itemien lukumäärän mukaan. Yhteinen instanssin nimi voi kattaa useita siipiä ja erilaisia lootteja.',
            dungeons=roadmaps(cat,bear,u),t0_5_prerequisites=[
            dict(dungeon='Scholomance',boss='Darkmaster Gandling',target='Wildheart Cowl',step=4),
            dict(dungeon='Lower Blackrock Spire',boss='Mother Smolderweb / Gizrul the Slavener',target='Wildheart Boots / Wildheart Spaulders',step=3),
            dict(dungeon='Stratholme (Undead)',boss='Baron Rivendare',target='Wildheart Kilt',step=3),
            dict(dungeon='Stratholme (Live)',boss='The Unforgiven',target='Wildheart Gloves',step=2),
            dict(dungeon='Upper Blackrock Spire',boss='General Drakkisath',target='Wildheart Vest',step=4)],
            t0_5_source=TIER,companion_costs='acquisition-cost-model.json',note='Blackrock Spire- ja Stratholme-reiteillä siipi, summon ja bossikohtaiset loot-ehdot ratkaisevat. Tarkista quest-prerequisitet ennen käyntiä.'))


if __name__=='__main__':
    main()
