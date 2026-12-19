import math, calc as c

def close(a,b,t=1e-9): assert abs(a-b)<t,(a,b)

# defaults of the original app: 350 USD, 50x, fx 280, fee 15 % of profit
bal, lev, fx, fee = 350.0, 50.0, 280.0, 0.15
pp = bal*lev                              # 17,500
# --- LONG, entry 100, mark 101
r = c.calculate_trade(True,100.0,101.0,pp,bal,lev,fx,fee,None,None,None)
close(r['qty'],175.0); close(r['sl'],99.3); close(r['tp1'],101.4); close(r['tp2'],102.8)
close(r['liq'],98.0)
close(r['fees'],175*0.15); close(r['net'],175-26.25); close(r['roi'],148.75/350); close(r['pkr'],148.75*280)
# --- SHORT, entry 100, mark 99 (profit) and mark 101 (loss, no fee)
r = c.calculate_trade(False,100.0,99.0,pp,bal,lev,fx,fee,None,None,None)
close(r['sl'],100.7); close(r['tp1'],98.6); close(r['tp2'],97.2); close(r['liq'],102.0); close(r['net'],148.75)
r = c.calculate_trade(False,100.0,101.0,pp,bal,lev,fx,fee,None,None,None)
close(r['net'],-175.0); close(r['fees'],0.0)
# target price: net 100 USD after 15 % fee -> gross 117.647 -> move 0.6723 on qty 175
r = c.calculate_trade(True,100.0,None,pp,bal,lev,fx,fee,100.0,None,None)
close(r['target_price_usd'],100+100/0.85/175)
# loss target is not fee-adjusted
r = c.calculate_trade(True,100.0,None,pp,bal,lev,fx,fee,-50.0,None,None)
close(r['target_price_usd'],100-50/175)
# ROI target 10 % of 350 = 35 USD net
r = c.calculate_trade(True,100.0,None,pp,bal,lev,fx,fee,None,10.0,None)
close(r['target_price_roi'],100+35/0.85/175)
# leverage from liq %: 2 % -> 50x ; 0.02 (fraction) -> 50x ; 0 -> None (old code could divide by zero)
close(c.lev_from_liq_pct_input(2),50.0); close(c.lev_from_liq_pct_input(0.02),50.0)
assert c.lev_from_liq_pct_input(0) is None
# liq <-> price
close(c.liq_price_from_factor(True,100,0.02),98.0); close(c.liq_factor_from_price(False,100,103),0.03)
assert c.liq_factor_from_price(True,100,101) is None           # wrong side -> None
# extra guard: leverage 0 -> None instead of ZeroDivisionError
assert c.calc_liq(True,100,0) is None
# parsing
assert c.safe_float('1,250.50')==1250.5 and c.safe_float('5%')==5.0 and c.safe_float('')is None and c.safe_float('nan') is None and c.safe_float('abc') is None
# liq source priority
f,s,m = c.pick_liq_source('short_price',100,100,2,None,None,103)
assert (s,m)==('short','price'); close(f,0.03)
f,s,m = c.pick_liq_source('',100,100,2,None,None,None); assert (s,m)==('long','pct')
# new outputs
r = c.calculate_trade(True,100.0,101.0,pp,bal,lev,fx,fee,None,None,None)
close(r['loss_sl'],-175*0.7); close(r['net_tp1'],175*1.4*0.85); close(r['net_tp2'],175*2.8*0.85); assert r['warning'] is None
# 200x leverage -> liq (0.5 %) is closer than SL (0.7 %) -> warning
r = c.calculate_trade(True,100.0,None,350*200,350,200,fx,fee,None,None,None); assert r['warning']
# custom SL / R multiples
sl,tp1,tp2 = c.calc_rr_levels(True,100,1.0,1.5,3.0); close(sl,99.0); close(tp1,101.5); close(tp2,103.0)
# grand totals
net,pkr,roi,st = c.grand_totals([{'net':100.0},{'net':-30.0},{'net':None}],350,280)
close(net,70.0); close(pkr,19600); close(roi,0.2); assert st=='PROFIT'
assert c.grand_totals([{'net':None}],350,280)[3]=='NO TRADE'
print('all calc tests passed')
