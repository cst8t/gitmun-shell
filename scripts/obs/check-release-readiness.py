#!/usr/bin/env python3
"""Check Shell build results, source revision and published package files."""

import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

PROJECT = 'home:cst8t:gitmun'
PACKAGE = 'gitmun-shell'
SINGLE_ADAPTER_TARGETS = {'openSUSE_Leap_15.6': 'gnome'}


def api(path):
    return ET.fromstring(subprocess.check_output(['osc', 'api', path], text=True))


def enabled(root, section, repository, arch):
    flags = root.find(section)
    if flags is None:
        return True
    matches = []
    for flag in flags:
        if flag.tag not in ('enable', 'disable'):
            continue
        repo = flag.get('repository')
        target_arch = flag.get('arch')
        if (repo is None or repo == repository) and (target_arch is None or target_arch == arch):
            matches.append((int(repo is not None) + int(target_arch is not None), flag.tag == 'enable'))
    return max(matches, default=(-1, True))[1]


def targets(project, package):
    result = []
    for repo in project.findall('repository'):
        name = repo.get('name')
        for element in repo.findall('arch'):
            arch = (element.text or '').strip()
            if not name or not arch:
                raise ValueError('Invalid project repository metadata')
            active = all(enabled(root, section, name, arch) for root in (project, package) for section in ('build', 'publish'))
            if name != 'AppImage' and active:
                result.append((name, arch))
    if not result or len(set(result)) != len(result):
        raise ValueError('No enabled OBS targets or duplicate targets')
    return result


def check(source_hash, version):
    source = api(f'/source/{PROJECT}/{PACKAGE}')
    if source.get('srcmd5') != source_hash:
        raise ValueError('OBS source revision changed while monitoring')
    project = api(f'/source/{PROJECT}/_meta')
    package = api(f'/source/{PROJECT}/{PACKAGE}/_meta')
    results = ET.fromstring(subprocess.check_output(['osc', 'results', '--xml', '--no-multibuild', PROJECT, PACKAGE], text=True))
    nodes = {(node.get('repository'), node.get('arch')): node for node in results.findall('result')}
    pending = []
    failures = []
    for repo, arch in targets(project, package):
        label = f'{repo}/{arch}'
        node = nodes.get((repo, arch))
        if node is None:
            pending.append(f'{label}: result missing')
            continue
        status = next((s.get('code') for s in node.findall('status') if s.get('package') == PACKAGE), None)
        if node.get('dirty') not in (None, 'false', '0'):
            pending.append(f'{label}: repository is being recalculated')
            continue
        if status in {'failed', 'broken', 'unresolvable', 'excluded', 'disabled'}:
            failures.append(f'{label}: {status}')
            continue
        if status != 'succeeded' or node.get('code') != 'published' or node.get('state') != 'published':
            pending.append(f"{label}: package={status or 'missing'}, repository={node.get('code')}/{node.get('state')}")
            continue
        history = api(f'/build/{PROJECT}/{repo}/{arch}/{PACKAGE}/_history')
        entries = history.findall('entry')
        if not entries or entries[-1].get('srcmd5') != source_hash:
            pending.append(f'{label}: build has not used submitted source')
            continue
        binaries = api(f'/build/{PROJECT}/{repo}/{arch}/{PACKAGE}')
        built = {item.get('filename', '') for item in binaries.findall('binary')}
        published_arch = 'amd64' if any(name.endswith('.deb') for name in built) else arch
        published = api(f'/published/{PROJECT}/{repo}/{published_arch}')
        names = {entry.get('name') for entry in published.findall('entry')}
        adapters = (SINGLE_ADAPTER_TARGETS[repo],) if repo in SINGLE_ADAPTER_TARGETS else ('kde', 'gnome')
        for component in ('core', *adapters):
            pattern = rf'gitmun-shell-{component}[-_]{re.escape(version)}-[^/]+\.(rpm|deb)'
            if not any(re.fullmatch(pattern, name) for name in built & names):
                pending.append(f'{label}: published {component} {version} missing')
    if failures:
        raise ValueError('OBS build failures:\n' + '\n'.join(failures))
    if pending:
        print('\n'.join(pending))
        return 2
    print('All enabled OBS targets have published the submitted version')
    return 0


def main():
    source_hash = os.environ.get('OBS_SOURCE_HASH', '')
    version = os.environ.get('OBS_VERSION', '')
    if not re.fullmatch(r'[0-9a-f]{32}', source_hash) or not re.fullmatch(r'(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)', version):
        print('OBS_SOURCE_HASH and OBS_VERSION are required', file=sys.stderr)
        return 1
    try:
        return check(source_hash, version)
    except (ET.ParseError, ValueError, OSError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
