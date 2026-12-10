#!/usr/bin/env python3
"""Node testleri icin GERCEK SQLite koprusu (node:sqlite olmayan Node 20 CI'si).

Neden: CI is akislari Node 20 kosar; `node:sqlite` Node 22+'da var. D1 ile ayni
SQL lehcesini (SQLite) olcmek isteyen bir .mjs testi, node:sqlite yoksa her
ifadeyi bu kopruye yollar: Python'un stdlib `sqlite3` modulu gercek SQLite'tir.

Girdi (stdin, JSON): {"db": "<dosya yolu>", "mod": "exec"|"all"|"get"|"run",
                      "sql": "...", "args": [...]}
Cikti (stdout, JSON): exec -> {} · all -> {"satirlar": [...]} ·
                      get -> {"satir": {...}|null} · run -> {"changes": n}
Hata: stderr'e mesaj, rc=2.
"""
import json
import sqlite3
import sys


def main():
    girdi = json.load(sys.stdin)
    baglanti = sqlite3.connect(girdi["db"])
    baglanti.row_factory = sqlite3.Row
    try:
        mod, sql, args = girdi["mod"], girdi["sql"], girdi.get("args") or []
        if mod == "exec":
            baglanti.executescript(sql)
            cikti = {}
        else:
            imlec = baglanti.execute(sql, args)
            if mod == "all":
                cikti = {"satirlar": [dict(s) for s in imlec.fetchall()]}
            elif mod == "get":
                s = imlec.fetchone()
                cikti = {"satir": dict(s) if s is not None else None}
            elif mod == "run":
                cikti = {"changes": imlec.rowcount}
            else:
                raise ValueError("bilinmeyen mod: %r" % mod)
        baglanti.commit()
    finally:
        baglanti.close()
    json.dump(cikti, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001 — kopru hatasi cagirana rc=2 ile doner
        sys.stderr.write("sqlite-kopru: %s\n" % e)
        sys.exit(2)
