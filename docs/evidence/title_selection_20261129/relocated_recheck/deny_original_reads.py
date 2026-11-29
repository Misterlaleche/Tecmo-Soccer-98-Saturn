import os, pathlib, runpy, sys
blocked = (pathlib.Path('/tmp/tecmo-title-select'), pathlib.Path('/tmp/tecmo-user-bug'))
def guard(event, args):
    if event != 'open' or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    path = pathlib.Path(os.fsdecode(args[0])).resolve()
    if any(path.is_relative_to(base) for base in blocked):
        raise PermissionError('Original experiment/build path denied during relocation check: ' + str(path))
sys.addaudithook(guard)
script = sys.argv[1]
sys.argv = sys.argv[1:]
runpy.run_path(script, run_name='__main__')
