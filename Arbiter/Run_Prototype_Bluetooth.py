"""Explicit Bluetooth route; HID fallback on open failure."""
import pathlib,os,sys,runpy,traceback
root=pathlib.Path(__file__).resolve().parent
os.chdir(root)
try:
    sys.argv=[str(root/'MadMax_HapticArbiter_Capture.py'),'--backend','x1nput-bluetooth']
    runpy.run_path(sys.argv[0],run_name='__main__')
except KeyboardInterrupt:print('Stopped.')
except Exception:traceback.print_exc()
finally:
    try:input('Press Enter to close...')
    except (EOFError,KeyboardInterrupt):pass
