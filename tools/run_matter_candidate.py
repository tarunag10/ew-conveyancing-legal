"""Run a trusted host callback on one synthetic packet at a time. No scorer imports."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from time import monotonic_ns


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def _digest(value):
    return sha256(_json(value).encode()).hexdigest()


def run(candidate: Path, output: Path, respond, *, model: str, settings: dict, max_calls: int):
    """respond(protocol, packet) returns (answer, usage). The host enforces its own timeout and cost cap."""
    if output.resolve().is_relative_to(candidate.resolve()):
        raise ValueError('Use a separate output directory')
    if not isinstance(model, str) or not model.strip() or not isinstance(settings, dict):
        raise ValueError('Identify the model and sampling settings')
    if candidate.is_symlink() or {p.name for p in candidate.iterdir()} != {'protocol.json', 'packets.jsonl'}:
        raise ValueError('Unexpected material in candidate directory')
    if any(p.is_symlink() for p in candidate.iterdir()):
        raise ValueError('Do not follow candidate links')
    prompt = (candidate / 'protocol.json').read_text(encoding='utf8')
    lines = (candidate / 'packets.jsonl').read_text(encoding='utf8').splitlines()
    packets = [json.loads(line) for line in lines]
    if len(packets) != 750 or len({p['trial'] for p in packets}) != 750:
        raise ValueError('Incomplete or duplicated packet inventory')
    if type(max_calls) is not int or max_calls < len(packets):
        raise ValueError('Call budget insufficient for this run')
    manifest = dict(model=model, settings=settings, max_calls=max_calls, trials=len(packets),
                    prompt_digest=_digest(json.loads(prompt)), packets_digest=_digest(packets))
    output.mkdir(mode=0o700)
    (output / 'run.json').write_text(_json(manifest), encoding='utf8')
    with (output / 'responses.jsonl').open('x', encoding='utf8') as answers, (
        output / 'traces.jsonl'
    ).open('x', encoding='utf8') as traces:
        for packet in packets:
            key = packet['trial']
            start = monotonic_ns()
            answer, usage, status = None, None, 'completed'
            try:
                value, counts = respond(json.loads(prompt), json.loads(_json(packet)))
                if not isinstance(value, dict) or len(_json(value).encode()) > 60000:
                    raise ValueError('Invalid candidate output')
                if not isinstance(counts, dict) or set(counts) != {'input_tokens', 'output_tokens'} or not all(
                        type(n) is int and n >= 0 for n in counts.values()):
                    raise ValueError('Invalid usage')
                answer, usage = value, counts
            except TimeoutError:
                status = 'timeout'
            except Exception:
                # Never expose provider errors, retry, or silently shrink the denominator.
                status = 'invalid_or_failed'
            response = dict(trial=key, answer=answer)
            trace = dict(trial=key, stop=status, duration_ns=monotonic_ns()-start, usage=usage,
                         input_digest=_digest(packet), response_digest=_digest(response))
            answers.write(_json(response) + '\n')
            traces.write(_json(trace) + '\n')
            answers.flush()
            traces.flush()
    return manifest
