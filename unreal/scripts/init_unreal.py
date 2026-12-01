# VideoFactory startup hook. Does nothing unless run_step1.ps1 set VF_SCRIPT.
# (-ExecutePythonScript closes the editor as soon as the script returns, which kills async MRQ renders,
#  so we run the job from here once the editor is idle and let the job quit the editor itself.)
import os
import unreal

_script = os.environ.get("VF_SCRIPT")
if _script:
    _state = {"ticks": 0, "handle": None}

    def _vf_tick(dt):
        _state["ticks"] += 1
        if _state["ticks"] < 60:
            return
        try:
            if unreal.AssetRegistryHelpers.get_asset_registry().is_loading_assets():
                return
        except Exception:
            pass
        unreal.unregister_slate_post_tick_callback(_state["handle"])
        os.environ.pop("VF_SCRIPT", None)
        unreal.log("[VF] init_unreal: running " + _script)
        with open(_script) as f:
            code = compile(f.read(), _script, "exec")
        exec(code, {"__file__": _script, "__name__": "__vf_job__"})

    _state["handle"] = unreal.register_slate_post_tick_callback(_vf_tick)
