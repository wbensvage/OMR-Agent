"""Finite symbol-only delivery receiver and separate cached evaluation join.

This adapter is an A-facing example, not an implementation of A's policy/state.
The runtime path never opens processor results, cached metrics or references.
"""
from hashlib import sha256
import json
import os
from pathlib import Path

from omr_agent.data.pdmx_knowledge import get, validate_implementation
from omr_agent.data.pdmx_research_access import pinned_json
from omr_agent.delivery.contracts import contained, descriptor, SHA

SCHEMA = 'paper-d-a-facing-symbol-delivery-v1'


def _shape(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys.split()):
        raise ValueError('Unknown or missing delivery fields')


def validate_runtime(document):
    """Closed allowlists apply before projection or candidate payload loading."""
    _shape(document, 'schema purpose task_id run_id profile_id profile_version Candidate KnowledgeBinding ToolResult')
    if (document['schema'] != SCHEMA or document['purpose'] != 'development_processing'
            or document['task_id'] != 'abc-reader-field-preservation'
            or document['profile_id'] != 'pdmx-faithful-development-v1'
            or document['profile_version'] != '1'):
        raise ValueError('Unsupported finite delivery scope')
    candidate = document['Candidate']
    _shape(candidate, 'candidate_id version asset native conversion')
    if any(not isinstance(value,str) or not value.strip() for value in
           (document['run_id'],candidate['candidate_id'],candidate['version'])):
        raise ValueError('Scalar runtime identities required')
    _shape(candidate['asset'], 'path sha256 bytes role')
    descriptor(candidate['asset'])
    if candidate['asset']['role'] != 'historical_model_prediction' or candidate['asset']['bytes'] > 2*1024*1024:
        raise ValueError('Only a bounded model prediction is visible')
    _shape(candidate['native'], 'format sha256_raw producer identity_origin')
    _shape(candidate['conversion'], 'cached_abc_sha256 source_rows_sha256 losslessness')
    if not isinstance(candidate['native']['producer'],str) or not candidate['native']['producer'].strip():
        raise ValueError('Scalar native producer required')
    if (candidate['native']['format'] != 'musicxml'
            or candidate['native']['identity_origin'] != 'previously_verified_historical_native'
            or candidate['conversion']['losslessness'] != 'UNKNOWN'
            or candidate['conversion']['cached_abc_sha256'] != candidate['asset']['sha256']):
        raise ValueError('Unsupported native/derived identity declaration')
    for digest in (candidate['native']['sha256_raw'], candidate['conversion']['source_rows_sha256']):
        if not isinstance(digest, str) or not SHA.fullmatch(digest):
            raise ValueError('Invalid identity SHA')
    knowledge = document['KnowledgeBinding']
    _shape(knowledge, 'knowledge_id version decision_version callable_ref source_sha256_lf allowed_purpose visible_fields')
    spec = get('D.F01')
    if knowledge != dict(knowledge_id=spec.knowledge_id, version=spec.version,
            decision_version=spec.decision_version, callable_ref=spec.implementation.callable_ref,
            source_sha256_lf=spec.implementation.source_sha256_lf,
            allowed_purpose='development_processing', visible_fields=['prediction_abc','operation_outcomes']):
        raise ValueError('Knowledge binding differs')
    tool = document['ToolResult']
    _shape(tool, 'result_sha256 receipt_sha256 operation_outcomes change_status seconds reader_calls incomplete_scope')
    _shape(tool['operation_outcomes'], 'F01 S21 S22 S24')
    if (any(value != 'unchanged' for value in tool['operation_outcomes'].values())
            or tool['change_status'] != 'unchanged'
            or tool['incomplete_scope'] != ['independent_content','whole_score_completeness','display']
            or type(tool['reader_calls']) is not int or tool['reader_calls'] != 8
            or type(tool['seconds']) not in (int,float) or not 0 <= tool['seconds'] <= 120):
        raise ValueError('This delivery binds the completed single NOOP run only')
    for key in ('result_sha256','receipt_sha256'):
        if not isinstance(tool[key],str) or not SHA.fullmatch(tool[key]):
            raise ValueError('Invalid tool result SHA')
    return document


def _write(path, value):
    temp = path.with_suffix(path.suffix+'.next')
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    os.replace(temp,path)


def receive(package, *, expected_manifest_sha256, output, root):
    """Actually load one prediction and submit its SHA through the narrow adapter."""
    package, output = Path(package).resolve(), Path(output).resolve()
    document = pinned_json(package/'handoff.json', expected_manifest_sha256)
    validate_runtime(document)
    validate_implementation(get('D.F01'),root)
    if output.exists() or output.is_relative_to(package):
        raise ValueError('A fresh recipient output outside the package is required')
    output.mkdir(parents=True,exist_ok=False)
    _write(output/'terminal.json',dict(state='RUNNING',planned=1,completed=0))
    try:
        asset = document['Candidate']['asset']
        path = contained(package,asset['path'])
        if path.is_symlink() or not path.is_file():
            raise ValueError('Regular candidate asset required')
        with path.open('rb') as stream:
            blob = stream.read(asset['bytes']+1)
        if len(blob) != asset['bytes'] or sha256(blob).hexdigest() != asset['sha256']:
            raise ValueError('Candidate byte identity differs')
        # Runtime has no path to the sender's evaluation receipts or processor archive.
        runtime = dict(document,prediction_abc=blob.decode('utf8'))
        _write(output/'runtime.json',runtime)
        (output/'submitted.abc').write_bytes(blob)
        submission = dict(schema='paper-d-a-facing-submission-v1',task_id=document['task_id'],
            run_id=document['run_id'],candidate_id=document['Candidate']['candidate_id'],
            candidate_sha256=sha256(blob).hexdigest(),candidate_bytes=len(blob),
            handoff_sha256=expected_manifest_sha256,
            runtime_sha256=sha256((output/'runtime.json').read_bytes()).hexdigest(),
            receiver_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
            purpose=document['purpose'],training_eligible=False,evaluation_eligible=False)
        _write(output/'submission.json',submission)
        _write(output/'terminal.json',dict(state='COMPLETE',planned=1,completed=1,
            music_reader_calls=0,reference_payload_reads=0))
        return submission
    except BaseException as error:
        _write(output/'terminal.json',dict(state='FAILED',planned=1,completed=0,error=repr(error),retry=False))
        raise


def join_cached_evaluation(submission_path, *, expected_submission_sha256,
                           evaluation_manifest, expected_evaluation_manifest_sha256, root):
    """Evaluation-side only: join an actual submission to prior pinned raw9 checks."""
    from omr_agent.data.pdmx_processor import equivalent
    submission = pinned_json(submission_path,expected_submission_sha256)
    _shape(submission,'schema task_id run_id candidate_id candidate_sha256 candidate_bytes handoff_sha256 runtime_sha256 receiver_sha256 purpose training_eligible evaluation_eligible')
    if (submission['purpose']!='development_processing' or submission['training_eligible'] is not False
            or submission['evaluation_eligible'] is not False
            or type(submission['candidate_bytes']) is not int or not 0 <= submission['candidate_bytes'] <= 2*1024*1024
            or submission['receiver_sha256'] != sha256(Path(__file__).read_bytes()).hexdigest()):
        raise ValueError('Submission scope or receiver version differs')
    directory=Path(submission_path).parent
    with (directory/'submitted.abc').open('rb') as stream:
        submitted=stream.read(submission['candidate_bytes']+1)
    if len(submitted)!=submission['candidate_bytes'] or sha256(submitted).hexdigest()!=submission['candidate_sha256']:
        raise ValueError('Actual submitted bytes differ')
    terminal=json.loads((directory/'terminal.json').read_text(encoding='utf8'))
    if terminal.get('state')!='COMPLETE' or terminal.get('planned')!=1 or terminal.get('completed')!=1:
        raise ValueError('Recipient has no completed submission')
    with (directory/'runtime.json').open('rb') as stream:
        runtime=stream.read(2*1024*1024+1)
    if len(runtime)>2*1024*1024 or sha256(runtime).hexdigest()!=submission['runtime_sha256']:
        raise ValueError('Runtime projection differs')
    manifest = pinned_json(evaluation_manifest,expected_evaluation_manifest_sha256)
    _shape(manifest,'schema receipt result post_submission authorization handoff_sha256 handoff')
    if (manifest['schema'] != 'paper-d-evaluation-cache-join-v1'
            or submission.get('schema') != 'paper-d-a-facing-submission-v1'
            or submission['handoff_sha256'] != manifest['handoff_sha256']):
        raise ValueError('Submission/evaluation context differs')
    handoff=pinned_json(contained(root,manifest['handoff']['path']),manifest['handoff']['sha256'])
    if manifest['handoff']['sha256']!=manifest['handoff_sha256']:
        raise ValueError('Handoff identity differs')
    projected=json.loads(runtime.decode('utf8'))
    prediction=projected.pop('prediction_abc',None)
    validate_runtime(projected)
    if (projected!=handoff or not isinstance(prediction,str) or prediction.encode('utf8')!=submitted
            or submission['candidate_id']!=handoff['Candidate']['candidate_id']
            or submission['task_id']!=handoff['task_id'] or submission['run_id']!=handoff['run_id']):
        raise ValueError('Recipient context differs from fixed handoff')
    documents = {}
    for key in ('receipt','result','post_submission','authorization'):
        binding = manifest[key]
        _shape(binding,'path sha256')
        documents[key] = pinned_json(contained(root,binding['path']),binding['sha256'])
    receipt,result,post,authorization = (documents[k] for k in ('receipt','result','post_submission','authorization'))
    candidate_sha = submission['candidate_sha256']
    if (receipt['state'] != 'COMPLETE' or receipt['result_sha256'] != manifest['result']['sha256']
            or receipt['stages']['C2']['sha256'] != candidate_sha
            or sha256(result['C2'].encode('utf8')).hexdigest() != candidate_sha
            or authorization['candidate_sha256'] != receipt['candidate_sha256']
            or receipt['candidate_sha256'] != sha256(result['C0'].encode('utf8')).hexdigest()):
        raise ValueError('Cached evaluation does not bind submitted candidate')
    for binding in authorization['implementation'].values():
        path = Path(binding['path'])
        if not path.resolve().is_relative_to(Path(root).resolve()) or sha256(path.read_bytes()).hexdigest()!=binding['sha256']:
            raise ValueError('Cached code/tool context differs')
    for stage in ('C0','C1','C2'):
        if sha256(result[stage].encode('utf8')).hexdigest()!=receipt['stages'][stage]['sha256']:
            raise ValueError('Cached stage differs')
    if (post['readers']['C1'] != result['baseline_readers']
            or post['readers']['C2'] != result['final_readers']):
        raise ValueError('Cached reader snapshots differ')
    statuses = dict(C0_to_C1_status='PASS' if equivalent(post['readers']['C0'],post['readers']['C1']) else 'UNKNOWN',
                    C1_to_C2_status='PASS' if equivalent(post['readers']['C1'],post['readers']['C2']) else 'UNKNOWN')
    if any(post[key] != value or receipt['post_submission'][key] != value for key,value in statuses.items()):
        raise ValueError('Cached evaluation summary differs')
    return dict(schema='paper-d-a-facing-evaluation-join-v1',state='COMPLETE',
        submission_sha256=expected_submission_sha256,candidate_sha256=candidate_sha,
        evaluation_manifest_sha256=expected_evaluation_manifest_sha256,
        cache_reuse='previously_executed_same_input_code_tools_task_raw9_self_preservation',
        statuses=statuses,Gold=None,independent_music_quality='UNKNOWN',
        whole_score_completeness='UNKNOWN',display='NOT_EVALUATED',new_music_reader_calls=0,
        reference_payload_reads=0,training_eligible=False,evaluation_eligible=False)
