"""Bone order of the shared skeleton."""
BONES = ('pelvis', 'torso', 'head', 'thigh-1', 'calf-1', 'foot-1', 'arm-1', 'fore-1', 'hand-1',
         'thigh1', 'calf1', 'foot1', 'arm1', 'fore1', 'hand1')
BONE_ID = {name: i for i, name in enumerate(BONES)}
