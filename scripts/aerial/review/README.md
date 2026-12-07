# Reviewing aerial updates before they go live

The aerial layer is only ever published after a person has looked at every change. These scripts make that fast
and repeatable. Working files go to `$HS_WORK` (default `~/hs-aerial-work`), never into the repo.

## Re-check or refresh an area

```
export HS_WORK=~/hs-aerial-work
python3 refresh_cache.py areas.json --year 2025        # areas.json: {"name": [lon0, lat0, lon1, lat1]}
                                                       # add --all to look for new pools everywhere in the boxes
python3 refresh_score.py ../model_fl 0.3               # score every cached candidate once (saved in $HS_WORK)
python3 refresh_apply.py ../model_fl 0.3 0.8 --write   # keep old points the new photos still support (>= 0.3),
                                                       # add new ones >= 0.8, write tiles
python3 audit_diff.py                                  # every dropped point (old vs new photo) and every added
                                                       # point (new photo) as image sheets in $HS_WORK
```

Look at every sheet. Put the decisions in `$HS_WORK/hand.json`:
`{"keep": [[lat, lon], ...], "drop": [[lat, lon], ...], "reject_add": [[lat, lon], ...]}`, run `refresh_apply.py`
again, then `audit_diff.py --nosheet` to confirm nothing unreviewed is left. Only "air" points may change; the
script reports any file where county or OSM data changed (it must say 0).

The Dec 2026 tarp-area decisions are in `hand_dec2026_tarp_areas.json`. With them, `refresh_apply.py` reproduces
the published tiles exactly (0 dropped, 0 added).

## Keeping the model honest

* `python3 evalmodel.py ../model_fl 0.6,0.7,0.8` scores the held-out test windows (Lee parcel polygons, Charlotte
  county points, plus CA/AZ/TX). Run it before using a model on new photos. Published numbers (Dec 2026, 0.7):
  Lee P 0.974 / R 0.596; Charlotte Oct-2025 P 0.915-0.955 / R 0.577-0.656.
* When NAIP flies Florida again, extract a few new windows (`../train/run_area.py` with `WATER_SCENE=1`), run
  `evalmodel.py`; if precision drops, label with `label_sheet.py`, add the labels to `../train/hand_labels.json`,
  and retrain with `../train/train_fl.py`. Every correction made during a review should go into the labels too.
* Never let the monthly workflow publish aerial points. It refreshes county records only.
