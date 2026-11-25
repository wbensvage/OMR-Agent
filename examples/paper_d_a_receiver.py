"""A-facing finite delivery example; no A policy, model or private reference."""
import argparse
import json
from pathlib import Path
from omr_agent.data.pdmx_knowledge_delivery import receive

def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--package',type=Path,required=True)
    parser.add_argument('--expected-manifest-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=receive(args.package,expected_manifest_sha256=args.expected_manifest_sha256,
                   output=args.output,root=Path(__file__).resolve().parents[1])
    print(json.dumps(result))

if __name__=='__main__':
    main()
