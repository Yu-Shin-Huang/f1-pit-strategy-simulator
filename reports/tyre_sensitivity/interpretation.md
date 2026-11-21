# Interpretation

Executed 16 configurations, with a separately optimized 61-lap plan for each
of three starting compounds (48 conditional optima), using the existing
research Python. No package installation or production parameter changes.
See [summary](summary.md), [raw results](results.json), and
[reproducible driver](../../full_race/tyre_sensitivity.py).

Baseline: Hard→Medium at lap 35 wins; Medium→Hard at lap 26 is only 0.6 s
slower. Soft→Hard at lap 19 is 7.18366 s slower. Equalizing replacement
warm-up profiles makes Hard and Medium exactly tied. Thus the 0.6 s
starting-order preference is attributable to asymmetric replacement warm-up
and the exemption for starting tyres, rather than a large race-time advantage
of the Hard starting strategy. Independent clean-air costs largely lack a
reason to prefer stint order beyond such boundaries.

Uniformly doubling degradation retains the Hard→Medium family and increases
Conserve laps from 10 to 37. Larger degradation alone can incentivize pace
management rather than extra stops. Doubling fresh-tyre pace spreads instead
makes Medium→Soft best, with Soft→Medium 0.6 s slower and Hard→Medium
2.055808 s slower. Halving pit loss to 11 s makes a two-stop strategy best;
this is a cost sensitivity, not an SC simulation.

An exploratory candidate doubles pace offsets (Soft 0, Medium 0.6, Hard 1.2
s/lap) and multiplies both degradation coefficients by 1.2. With existing
warm-up, all three starts prefer two stops, and their total-time spread is
only 1.2 s: H→M→S (23,45), M→H→S (22,45), S→H→M (16,39).
Equalizing warm-up for this candidate changes H/M back to one stop, with
the Soft two-stop plan only 0.143829 s behind. Stop-count competition is
therefore sensitive to warm-up too; the candidate requires integrated race
tests before adoption. Do not change warm-up merely to force diverse starts.

These are deterministic GREEN clean-air optima, with existing pace choices,
inventory and compound rules. They do not measure multi-car competitiveness,
SC/VSC responses or empirical realism. A shared plan selection still gives
all identical controllers the same start, even when alternatives are close.
The historical Singapore scenario should remain unchanged; any accepted
synthetic comparison profile should be separately named and documented.
