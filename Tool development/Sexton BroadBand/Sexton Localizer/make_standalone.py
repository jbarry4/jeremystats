# -*- coding: utf-8 -*-
"""Make this folder self-contained, so it can be copied to a computer without the lab repository (the lab laptop,
the rig's receiver): copies the Sexton code it runs (v3/sexton, v2's features, v1's class list, the atlas reader, the
Neuralynx reader) into vendor/, and the atlas files the "where in the brain" panel reads into
vendor/LOCALAPPDATA/Jarvis/seahorse_raw (about 160 MB). Model bundles in models/ travel as they are.

    python make_standalone.py            (then copy the whole "Sexton Localizer" folder)

Run it again after the Sexton code changes. engine/core.py uses vendor/ whenever it exists, the repository otherwise.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
SB = os.path.dirname(HERE)
V = os.path.join(HERE, 'vendor')
JARVIS_BACKEND = os.path.normpath(os.path.join(SB, '..', '..', '_Jarvis', 'app', 'backend'))
ATLAS_FILES = ('hip10_labels.npy', 'hip10_meta.json', 'annotation_25.nrrd', 'annotation_10.nrrd', 'structure_graph_1.json')


def copytree(src, dst, ignore=('__pycache__',)):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*ignore))


def main():
    os.makedirs(V, exist_ok=True)
    copytree(os.path.join(SB, 'v3', 'sexton'), os.path.join(V, 'v3', 'sexton'))
    for f in ('EXCLUDED_MUTANTS.csv', 'test_set.json', 'anchors_v3.csv', 'atlas_spacing.json'):
        p = os.path.join(SB, 'v3', f)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(V, 'v3', f))
    os.makedirs(os.path.join(V, 'v2'), exist_ok=True)
    for f in ('features.py', 'paths.py'):
        shutil.copy2(os.path.join(SB, 'v2', f), os.path.join(V, 'v2', f))
    os.makedirs(os.path.join(V, 'model'), exist_ok=True)
    shutil.copy2(os.path.join(SB, 'model', 'common.py'), os.path.join(V, 'model', 'common.py'))
    os.makedirs(os.path.join(V, 'code'), exist_ok=True)
    shutil.copy2(os.path.join(SB, 'code', 'atlas.py'), os.path.join(V, 'code', 'atlas.py'))
    nlx = os.path.join(JARVIS_BACKEND, 'nlx.py')
    if os.path.exists(nlx):
        shutil.copy2(nlx, os.path.join(V, 'v3', 'sexton', 'vendor', 'nlx.py'))
    raw = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Jarvis', 'seahorse_raw')
    dst = os.path.join(V, 'LOCALAPPDATA', 'Jarvis', 'seahorse_raw')
    os.makedirs(dst, exist_ok=True)
    for f in ATLAS_FILES:
        if os.path.exists(os.path.join(raw, f)):
            shutil.copy2(os.path.join(raw, f), os.path.join(dst, f))
        else:
            print('atlas file not found (the atlas panel will say so):', f)
    print('vendored into', V)


if __name__ == '__main__':
    main()
