"""Generate typed, lock-preserving calls for the Windows x64 render thread.

Only synchronous value draws and state changes belong here. Keep blocking I/O,
GPU readbacks, allocation, window events and the frame swap outside this path.
"""
# Signature is checked against the loaded raylib CFFI module before installation.
CALLS = {
    "SetShaderValue": "Shader int ptr int", "SetShaderValueV": "Shader int ptr int int",
    "SetShaderValueMatrix": "Shader int Matrix", "MatrixMultiply": "Matrix Matrix",
    "BeginTextureMode": "RenderTexture", "EndTextureMode": "", "rlDrawRenderBatchActive": "",
    "DrawMesh": "Mesh Material Matrix", "DrawTextEx": "Font text Vector2 float float Color",
    "DrawCube": "Vector3 float float float Color", "DrawModel": "Model Vector3 float Color",
    "DrawModelEx": "Model Vector3 Vector3 float Vector3 Color",
    "DrawCylinderEx": "Vector3 Vector3 float float int Color",
    "BeginShaderMode": "Shader", "EndShaderMode": "", "BeginBlendMode": "int", "EndBlendMode": "",
    "DrawRectangleRoundedLinesEx": "Rectangle float int float Color",
    "DrawRectangleRounded": "Rectangle float int Color", "DrawTriangle": "Vector2 Vector2 Vector2 Color",
    "DrawCircle": "int int float Color", "DrawTexturePro": "Texture Rectangle Rectangle Vector2 float Color",
    "rlEnableShader": "uint", "rlDisableShader": "", "rlEnd": "", "EndMode3D": "",
    "rlActiveTextureSlot": "int", "rlSetTexture": "uint", "rlEnableTexture": "uint",
    "rlDisableTexture": "", "rlActiveDrawBuffers": "int", "rlSetUniform": "int ptr int int",
}
SIZES = dict(Mesh=120, Material=40, Shader=16, Matrix=64, Font=48, Model=136, Texture=20,
             Vector2=8, Vector3=12, Rectangle=16, Color=4, RenderTexture=44)
SCALAR = dict(ptr="void *", text="char *", uint="unsigned int", int="int", float="float")


def generate():
    lines = []
    for t, size in SIZES.items():
        if t not in ("Mesh","Material","Shader","Matrix"):
            lines.append(f"ctypedef struct {t}:\n    uint32_t words[{size//4}]")
    lines.extend(["cdef class FrameCalls:", "    cdef object ffi, lib", "    cdef uintptr_t entry[%d]" % len(CALLS)])
    lines.extend(f"    cdef object type_{t}" for t in SIZES)
    lines += ["    def bind(self, rl):", "        self.ffi, self.lib = rl.ffi, rl.rl", "        bound = {}"]
    for t, size in SIZES.items():
        lines.append(f"        self.type_{t} = rl.ffi.typeof('{t}')")
        lines.append(f"        if rl.ffi.sizeof(self.type_{t}) != {size}: return {{}}")
    methods = []
    for i, (name, args) in enumerate(CALLS.items()):
        types = args.split()
        result = "Matrix" if name == "MatrixMultiply" else "void"
        signature = ("struct " if result == "Matrix" else "") + result + "(*)(" + ", ".join(
            SCALAR.get(t, "struct "+t) for t in types) + ")"
        lines += [f"        if rl.ffi.typeof(self.lib.{name}).cname == {signature!r}:",
                  f"            self.entry[{i}] = rl.ffi.cast('uintptr_t',rl.ffi.addressof(self.lib,'{name}'))",
                  f"            bound['{name}'] = self.{name}"]
        names = [f"a{j}" for j in range(len(types))]
        params, test, prepare, values = ["self"], [], [], []
        for t, a in zip(types, names):
            params.append((SCALAR[t]+" " if t in ("int","float","uint") else "")+a)
            if t in SIZES:
                if t in ("Vector2","Vector3","Color","Rectangle","Matrix"):
                    prepare.append(f"        if type({a}) is tuple or type({a}) is list: {a} = self.ffi.new('{t} *',{a})[0]")
                test.append(f"not isinstance({a},self.ffi.CData) or self.ffi.typeof({a}) is not self.type_{t}")
                values.append(f"(<{t}*><uintptr_t>self.ffi.cast('uintptr_t',self.ffi.addressof({a})))[0]")
            elif t == "ptr":
                test.append(f"not isinstance({a},self.ffi.CData) or self.ffi.typeof({a}).kind not in ('array','pointer')")
                values.append(f"<void*><uintptr_t>self.ffi.cast('uintptr_t',{a})")
            else:
                if t == "text":
                    test.append(f"type({a}) is not bytes")
                values.append(a)
        methods.append(f"    def {name}({','.join(params)}):")
        methods.append(f"        if not self.entry[{i}]: raise RuntimeError('unbound {name}')")
        methods.extend(prepare)
        if test:
            methods.append(f"        if {' or '.join(test)}: return self.lib.{name}({','.join(names)})")
        cargs = ",".join(SCALAR.get(t,t) for t in types)
        call = f"(<{result} (*)({cargs}) noexcept>self.entry[{i}])({','.join(values)})"
        if result == "void":
            methods.append("        "+call)
        else:
            methods += ["        out = self.ffi.new('Matrix *')",
                        "        (<Matrix*><uintptr_t>self.ffi.cast('uintptr_t',out))[0] = "+call,
                        "        return out[0]"]
    return "\n".join(["", *lines, "        return bound", *methods, ""])
