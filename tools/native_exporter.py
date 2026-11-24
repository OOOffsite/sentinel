"""Run the optional native metadata module in the same pinned exporter process."""
import argparse, os, shutil
from pathlib import Path

def main():
    parser=argparse.ArgumentParser(description=__doc__,epilog='Supply --upstream PINNED_MODULE --evidence-config REVIEWED_JSON followed by the unchanged upstream exporter flags.')
    parser.add_argument('--node',default='node',help='Installed Node22/24 executable; no runtime is downloaded')
    args,rest=parser.parse_known_args()
    node=shutil.which(args.node)
    if not node:parser.error('Node executable not found')
    script=Path(__file__).resolve().parents[1]/'exporter'/'native-evidence.mjs'
    os.execv(node,[node,str(script),*rest])

if __name__=='__main__':main()
