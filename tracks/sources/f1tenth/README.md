# F1TENTH source data

`Budapest_centerline.csv` comes from [f1tenth/f1tenth_racetracks](https://github.com/f1tenth/f1tenth_racetracks/tree/b95c4eff766f6367d66b310ea20cd2c9563712c0/Budapest), revision `b95c4eff766f6367d66b310ea20cd2c9563712c0`. The upstream license is included in `LICENSE`. Attribution and conversion details are also recorded in `tracks/budapest.json`.

The imported track multiplies coordinates by 10 and replaces the source width with a constant 12 m road. Requested checkpoint spacing is 25 m. This represents a simulation road around the processed centerline, not a surveyed full-size circuit.

Recreate it into a new file from the project root:

```sh
python tools/import_f1tenth.py tracks/sources/f1tenth/Budapest_centerline.csv /tmp/budapest-recreated.json --scale 10 --width 12 --name f1tenth_budapest
```

The committed JSON additionally records the upstream revision and local source path.
