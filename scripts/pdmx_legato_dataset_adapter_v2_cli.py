"""Export a signed development train/validation view without starting a trainer."""
import argparse
import json

from omr_agent.data.pdmx_legato_dataset_adapter import export_signed_v2_trainval


def main(argv=None):
    parser = argparse.ArgumentParser(__doc__)
    for key in ("repo-root", "train-root", "val-root", "replay-root", "acceptance",
                "acceptance-sha", "split-contract", "output"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args(argv)
    result = export_signed_v2_trainval(
        args.repo_root, args.train_root, args.val_root, args.replay_root,
        args.acceptance, args.acceptance_sha, args.split_contract, args.output,
    )
    print(json.dumps({
        "split_rows": result["split_rows"],
        "actual_rows_verified": result["actual_rows_verified"],
        "accepted_changes_v2": result["accepted_changes_v2"],
        "trainer_started": False,
    }))


if __name__ == "__main__":
    main()
