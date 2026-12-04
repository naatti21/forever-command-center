"""Price a path from local observed quotes; unknown inputs remain unknown."""
import argparse
import json
import math
from pathlib import Path

def amount(v):
    if type(v) not in (int,float) or not math.isfinite(v) or v<0:
        raise ValueError('Inputs must be finite nonnegative numbers')
    return v

def cost(items, prices):
    missing=sorted(set(items)-set(prices))
    subtotal=sum(amount(n)*amount(prices[k]) for k,n in items.items() if k in prices)
    return dict(known_subtotal=subtotal,unpriced=missing,total=None if missing else subtotal)

def model(data):
    basket=cost(data['materials'],data['quotes'])
    components=[data.get(k) for k in ('training','recipe','displaced_gathering','lost_recipes','hours','value_per_hour')]
    result=None
    if basket['total'] is not None and all(x is not None for x in components):
        trainer,recipe,lost_flow,lost_recipes,hours,hour_value=map(amount,components)
        result=basket['total']+trainer+recipe+lost_flow+lost_recipes+hours*hour_value
    unit=data.get('savings_per_unit')
    return dict(basket=basket,switch_gold_equivalent=result,
      break_even_units=result/unit if result is not None and unit is not None and amount(unit)>0 else None,
      price_sensitivity={str(scale):None if result is None else result+(scale-1)*basket['total'] for scale in (.5,1,1.5,2)})

if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('inputs',type=Path)
    print(json.dumps(model(json.loads(args.parse_args().inputs.read_bytes())),indent=2,allow_nan=False))
