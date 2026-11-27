"""Inspect the pinned historical source diagnostic; no XML/ABC body loading."""
import argparse
import json
from pathlib import Path
from omr_agent.data.pdmx_knowledge_execution import bind_archived_source_diagnostic, bind_archived_semantic_diagnostic

def main():
    parser=argparse.ArgumentParser(__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--expected-receipt-sha256',required=True)
    parser.add_argument('--semantic-review',type=Path)
    parser.add_argument('--expected-semantic-review-sha256')
    args=parser.parse_args()
    result=bind_archived_source_diagnostic(args.receipt,expected_receipt_sha256=args.expected_receipt_sha256,
        root=Path(__file__).resolve().parents[1])
    if bool(args.semantic_review) != bool(args.expected_semantic_review_sha256):
        parser.error('Both semantic review path and SHA are required')
    if args.semantic_review:
        result['separate_semantic_cache']=bind_archived_semantic_diagnostic(args.semantic_review,
            expected_review_sha256=args.expected_semantic_review_sha256,
            root=Path(__file__).resolve().parents[1])
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
