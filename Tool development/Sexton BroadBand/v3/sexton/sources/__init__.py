# -*- coding: utf-8 -*-
"""Source modules: each turns one repository into unit specs (plan) and opens a reader per unit.

A source module defines SOURCES = {key: (plan_function, reader_function)}.
  plan() -> list of unit dicts (unit, source, tier, subject, dedupe, label_kind, error_um, ...)
  reader(unit) -> an object with the reader interface in sexton/shard.py
Units are cached in <root>/units/<source>.jsonl by sexton.run (plan once, run many).
"""
import importlib

MODULES = ['sexton.sources.tier_a', 'sexton.sources.allen', 'sexton.sources.ibl', 'sexton.sources.other',
           'sexton.sources.buzsaki_globus', 'sexton.sources.pten', 'sexton.sources.ibl_agg', 'sexton.sources.barry',
           'sexton.sources.dandi_more']


def registry():
    out = {}
    for m in MODULES:
        try:
            mod = importlib.import_module(m)
        except ModuleNotFoundError as e:
            if e.name == m:
                continue
            raise
        out.update(mod.SOURCES)
    return out
