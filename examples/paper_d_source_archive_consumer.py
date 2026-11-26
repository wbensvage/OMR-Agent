"""Inspect the pinned historical source diagnostic; no XML/ABC body loading."""
import argparse
import json
from pathlib import Path
from omr_agent.data.pdmx_knowledge_execution import bind_archived_source_diagnostic

def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--expected-receipt-sha256',required=True)
    args=parser.parse_args()
    result=bind_archived_source_diagnostic(args.receipt,expected_receipt_sha256=args.expected_receipt_sha256,
        root=Path(__file__).resolve().parents[1])
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
