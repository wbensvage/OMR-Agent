"""One explicitly authorized historical prediction; symbol-only development use."""
import argparse
from hashlib import sha256
import json
import os
import ctypes
import sys
from pathlib import Path

from omr_agent.data.pdmx_knowledge import get, assess_context, validate_implementation
from omr_agent.data.pdmx_research_access import pinned_json
from omr_agent.data.pdmx_processing_scope import build_scope, validate_executed_operations
from omr_agent.data import pdmx_processor as processor
from omr_agent.data.pdmx_processor import process, prepare_task_context, inspect, equivalent
from omr_agent.delivery.bundle import Bundle
from omr_agent.delivery.dataset import PortableDataset
from omr_agent.data.pdmx_rollback import prepare_restore


def process_creation_identity():
    """Return a process-start identity using the native operating-system clock."""
    if sys.platform.startswith('linux'):
        stat = Path('/proc/self/stat').read_text(encoding='ascii')
        close = stat.rfind(')')
        if close < 0:
            raise OSError('Cannot parse Linux worker identity')
        fields = stat[close + 2:].split()
        if len(fields) <= 19:
            raise OSError('Linux worker identity is incomplete')
        value = int(fields[19])
        if value <= 0:
            raise OSError('Linux worker creation time is invalid')
        return {'kind': 'linux_proc_start_ticks', 'value': value}
    if os.name != 'nt':
        raise OSError('Unsupported worker identity platform')
    from ctypes import wintypes
    created, exited, kernel, user = (wintypes.FILETIME() for _ in range(4))
    api = ctypes.windll.kernel32
    api.GetCurrentProcess.restype = wintypes.HANDLE
    api.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)]*4
    api.GetProcessTimes.restype = wintypes.BOOL
    if not api.GetProcessTimes(api.GetCurrentProcess(), ctypes.byref(created),
                               ctypes.byref(exited), ctypes.byref(kernel), ctypes.byref(user)):
        raise OSError('Cannot determine worker creation time')
    return {'kind': 'windows_filetime',
            'value': (created.dwHighDateTime << 32) | created.dwLowDateTime}


def process_creation_filetime():
    """Compatibility accessor for callers that only store the numeric value."""
    return process_creation_identity()['value']


def preservation_status(readers_a, readers_b):
    if not all(processor._complete_reader_snapshot(readers.get(version))
               for readers in (readers_a, readers_b) for version in ('v238','v245')):
        return 'UNKNOWN'
    return 'PASS' if equivalent(readers_a, readers_b) else 'FAIL'


def authorize(contract, bundle, root):
    """Check a task-specific use grant before PortableDataset opens any payload."""
    if (contract.get('schema') != 'paper-d-single-prediction-processing-v1'
            or contract.get('purpose') != 'development_processing'
            or contract.get('candidate_role') != 'historical_model_prediction'
            or contract.get('case_count') != 1
            or contract.get('selection') != 'lexicographically_first_verified_dev_model_page'
            or contract.get('replacement_allowed') is not False
            or contract.get('reference_use') != 'not_used'
            or contract.get('image_use') != 'not_used'
            or contract.get('training_eligible') is not False
            or contract.get('evaluation_eligible') is not False):
        raise ValueError('Unsupported processing authorization')
    if sha256(Path(__file__).read_bytes()).hexdigest() != contract['caller_sha256']:
        raise ValueError('Frozen caller differs')
    if bundle.manifest_sha256 != contract['manifest_sha256']:
        raise ValueError('Package binding differs')
    if len(bundle.manifest['records']) != 1 or len(bundle.files) != 1:
        raise ValueError('Exactly one prediction input and record required')
    record = bundle.manifest['records'][0]
    asset = next(iter(bundle.files.values()))
    if (record['record_id'] != contract['record_id'] or record['split'] != 'dev'
            or record['smoke'] != {'input_asset_id': asset['asset_id']}
            or asset['role'] != 'input' or asset['sha256'] != contract['candidate_sha256']
            or asset['bytes'] != contract['candidate_bytes']
            or record['exposure'] != 'development_exposed'
            or record['held'] is not False or asset['held'] is not False):
        raise ValueError('Prediction identity, role or exposure differs')
    if (contract.get('budget') != {'cases': 1, 'reader_calls': 18, 'seconds': 120}
            or contract.get('source_group') != 'instrument_unconfirmed'):
        raise ValueError('Unsupported fixed development budget or source group')
    # These are immutable metadata pins, not a request to open native/image/reference assets.
    for binding in contract['metadata_bindings']:
        pinned_json(root / binding['path'], binding['sha256'])
    spec = get('D.F01')
    if (contract['knowledge_id'] != spec.knowledge_id
            or contract['knowledge_version'] != spec.version):
        raise ValueError('Knowledge version differs')
    context = assess_context(spec, purpose=contract['purpose'], evidence_roles={'candidate'})
    if not context['ready_for_caller_validation']:
        raise ValueError('Knowledge context unavailable')
    implementation = validate_implementation(spec, root)
    task = prepare_task_context(contract['source_group'], profile=spec.processor_profile,
                                enable_spelling=True)
    task.update(image_tier='symbol_only', image=None, source_mode='not_used', reference_descriptors=[])
    scope = build_scope(contract['source_group'], profile=spec.processor_profile,
                        enable_spelling=True, task=task)
    if scope['implementation'] != contract['implementation']:
        raise ValueError('Frozen implementation differs')
    return spec, implementation, task, scope


def run(bundle, contract, output, root):
    spec, implementation, task, scope = authorize(contract, bundle, root)
    output = Path(output).resolve()
    if (output != Path(contract['output_directory']).resolve()
            or output.exists() or output.is_relative_to(bundle.root)):
        raise ValueError('Choose a new output outside the package')
    output.mkdir(parents=True, exist_ok=False)
    def write(name, value):
        temp = output/(name+'.next')
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf8')
        os.replace(temp, output/name)
    calls = 0
    creation_identity = process_creation_identity()
    phase = 'loading'
    def checkpoint(state, **extra):
        write('terminal.json', dict(state=state, planned_cases=1,
            completed_cases=1 if state=='COMPLETE' else 0,
            reader_calls_started=calls,phase=phase,pid=os.getpid(),
            process_creation_identity=creation_identity,
            creation_time_windows_filetime=(creation_identity['value']
                if creation_identity['kind']=='windows_filetime' else None),**extra))
    checkpoint('RUNNING')
    original_reader = processor.abc2xml
    def bounded_reader(*args, **kwargs):
        nonlocal calls
        if calls >= contract['budget']['reader_calls']:
            raise RuntimeError('Frozen reader budget exhausted')
        calls += 1
        checkpoint('RUNNING')
        return original_reader(*args, **kwargs)
    processor.abc2xml = bounded_reader
    try:
        # Loading and processing have separate grants; the old smoke loader is unchanged.
        item = PortableDataset(bundle)[0]
        text = item['input_bytes'].decode('utf8')
        if sha256(text.encode('utf8')).hexdigest()!=contract['candidate_sha256']:
            raise ValueError('Candidate text identity differs')
        phase = 'processor'
        result = process(text, contract['source_group'], profile=spec.processor_profile,
                         enable_spelling=True, task=task)
        validation = validate_executed_operations(scope, result)
        result['result_schema'] = 'pdmx-development-result-v1'
        if sha256(result['C0'].encode('utf8')).hexdigest()!=contract['candidate_sha256']:
            raise ValueError('C0 differs from frozen candidate')
        write('result.json', result)
        stages = {}
        for name in ('C0', 'C1', 'C2'):
            blob = result[name].encode('utf8')
            (output/(name+'.abc')).write_bytes(blob)
            stages[name] = dict(sha256=sha256(blob).hexdigest(), bytes=len(blob))
        # Post-submission check reads the committed stage bytes, not in-memory proposals.
        submitted = {}
        phase = 'post_submission'
        for name in ('C0', 'C1', 'C2'):
            blob = (output/(name+'.abc')).read_bytes()
            if sha256(blob).hexdigest() != stages[name]['sha256']:
                raise ValueError('Submitted stage changed')
            submitted[name] = inspect(blob.decode('utf8'))
        post_submission = dict(readers=submitted,
            C0_to_C1_status=preservation_status(submitted['C0'], submitted['C1']),
            C1_to_C2_status=preservation_status(submitted['C1'], submitted['C2']),
            source_reference_used=False)
        write('post_submission.json', post_submission)
        result_sha = sha256((output/'result.json').read_bytes()).hexdigest()
        restored, rollback = prepare_restore(output, expected_result_sha256=result_sha, target='C0')
        if sha256(restored).hexdigest()!=contract['candidate_sha256']:
            raise ValueError('Rollback differs from candidate')
        write('rollback.json', rollback)
        receipt = dict(state='COMPLETE', planned_cases=1, completed_cases=1,
            binding_kind='knowledge_bound_new_development_execution',
            knowledge_id=spec.knowledge_id, knowledge_version=spec.version,
            implementation=implementation, candidate_sha256=contract['candidate_sha256'],
            native_identity=contract['native_identity'], conversion_identity=contract['conversion_identity'],
            task=result['task'], task_sha256=result['task_sha256'], operations_validation=validation,
            reader_preserved=result['reader_preserved'], spelling_status=result['spelling']['status'],
            reader_calls=calls, post_submission={k:v for k,v in post_submission.items() if k!='readers'},
            result_sha256=result_sha, rollback=rollback,
            stages=stages, reference_payload_reads=0, image_reads=0,
            independent_content='UNKNOWN', whole_score_completeness='UNKNOWN', display='NOT_EVALUATED',
            training_eligible=False, evaluation_eligible=False, E3_complete=False, score_delta=0)
        write('receipt.json', receipt)
        checkpoint('COMPLETE')
        return receipt
    except BaseException as error:
        checkpoint('FAILED', error=type(error).__name__+': '+str(error), retry=False)
        raise
    finally:
        processor.abc2xml = original_reader


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--contract', type=Path, required=True)
    parser.add_argument('--expected-contract-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    contract = pinned_json(args.contract, args.expected_contract_sha256)
    receipt = run(Bundle(args.bundle), contract, args.output, root)
    print(json.dumps(receipt, ensure_ascii=False))


if __name__ == '__main__':
    main()
