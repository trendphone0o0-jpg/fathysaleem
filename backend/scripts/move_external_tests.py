import shutil
import glob
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, 'external_tests')
if not os.path.exists(TARGET):
    os.makedirs(TARGET)

moved = []
for path in glob.glob(os.path.join(ROOT, 'test_*.py')):
    fname = os.path.basename(path)
    dest = os.path.join(TARGET, fname)
    shutil.move(path, dest)
    moved.append(fname)

print('MOVED_FILES_COUNT:', len(moved))
for f in moved:
    print('MOVED:', f)
