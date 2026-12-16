"""Collect explicitly selected attachments into a new workspace folder."""
import argparse
import json
from pathlib import Path
import shutil
import stat
import sys


def collect(paths, destination):
    folder = Path(destination)
    if folder.anchor or len(folder.parts) != 1 or folder.name in ('', '.', '..'):
        raise ValueError('Choose a new folder name directly under the working directory')
    inputs = []
    for item in paths:
        source = Path(item)
        info = source.lstat()
        if (not stat.S_ISREG(info.st_mode) or
                getattr(info, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0)):
            raise ValueError(f'Expected a regular file: {source.name}')
        if source.suffix.lower() not in ('.pdf', '.docx', '.pptx') or source.name.startswith('~$'):
            raise ValueError(f'Expected a PDF, DOCX or PPTX file: {source.name}')
        inputs.append(source)
    if not inputs:
        raise ValueError('Specify at least one attachment')

    # Keep same-named attachments distinct and in the order chosen by the user.
    # No parent directory is enumerated. Never reuse an earlier input snapshot.
    folder.mkdir(mode=0o700, exist_ok=False)
    names = []
    for number, source in enumerate(inputs, 1):
        name = f'{number:04d}-{source.name}'
        with source.open('rb') as original, (folder / name).open('xb') as copy:
            shutil.copyfileobj(original, copy, length=1024 * 1024)
        names.append(name)
    return {'input': str(folder.resolve()), 'files': names}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, help='New folder name under the working directory')
    parser.add_argument('files', nargs='+', help='One path per selected attachment')
    args = parser.parse_args()
    try:
        print(json.dumps(collect(args.files, args.out)))
    except (OSError, ValueError) as error:
        sys.exit(f'Collection stopped. Do not use an incomplete folder. {error}')
