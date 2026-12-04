"""Protect the Feralheart contrast from the acquisition-profile neck swap."""
from common import HERE,engine
from relic_lab import stats,rows_for
from publish_results import interaction
from profession import write

def main():
    variants=[('cat','raid-rear-180',i,'bleed-pool',v,'holdout')
              for i in [0,220606] for v in ['base','no-four-isolated']]
    rows=[stats(r) for r in rows_for(variants)]
    lookup={(r['item_id'],r['variant']):r for r in rows}
    ordered=[lookup[k] for k in [(220606,'base'),(0,'base'),(220606,'no-four-isolated'),(0,'no-four-isolated')]]
    write('isolated-feralheart',dict(contrast=interaction(ordered,'dps'),rows=rows,
          definition='(Dream−empty at 4p) − (Dream−empty with wrist replaced, 3p); same neck, APL and talent string.'))
if __name__=='__main__':main()
