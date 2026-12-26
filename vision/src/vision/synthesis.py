import math
import bpy
import bmesh
import random
import mathutils
from PIL import Image


def get_fiber_mat():
    if "fiber_white" in bpy.data.materials:
        return bpy.data.materials["fiber_white"]

    mat = bpy.data.materials.new("fiber_white")
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Transmission Weight"].default_value = random.uniform(0.8, 1.0)
    bsdf.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    bsdf.inputs["Roughness"].default_value = random.uniform(0.5, 0.0)
    bsdf.inputs["IOR"].default_value = 1.5
    return mat

def create_shadeless(name, color):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)

    nodes = mat.node_tree.nodes
    nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    emit = nodes.new('ShaderNodeEmission')
    emit.inputs['Color'].default_value = color
    mat.node_tree.links.new(emit.outputs['Emission'], out.inputs['Surface'])
    return mat


def get_ground_mat(name = "RepeatingMat", texture_path = "../../assets/grass.jpg", size = 200, tiles_per_meter = 0.2):
    mat = bpy.data.materials.new(name="RepeatingMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type="ShaderNodeOutputMaterial")
    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    tex_image = nodes.new(type="ShaderNodeTexImage")
    mapping = nodes.new(type="ShaderNodeMapping")
    tex_coord = nodes.new(type="ShaderNodeTexCoord")

    bsdf.inputs["Roughness"].default_value = 0.95
    bsdf.inputs["Specular IOR Level"].default_value = 0.01
    bsdf.inputs["Diffuse Roughness"].default_value = 0.94

    tex_image.image = bpy.data.images.load(
     texture_path, check_existing=True
    )
    tex_image.extension = "REPEAT"

    mapping.inputs["Scale"].default_value = (
     size * tiles_per_meter,
     size * tiles_per_meter,
     1.0,
    )

    links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], tex_image.inputs["Vector"])
    links.new(tex_image.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat


def make_fiber(start=(2, 5, 1.1), end=(-2, 5, 1.1), segments=20, pin = 2, num = 0):
    mesh = bpy.data.meshes.new("SubdividedString")
    fiber = bpy.data.objects.new("SubdividedString", mesh)

    # Link to scene first so physics can bake
    bpy.context.scene.collection.objects.link(fiber)
    fiber.name = f"Fiber{num}"

    bm = bmesh.new()
    v1 = bm.verts.new(start)
    v2 = bm.verts.new(end)
    edge = bm.edges.new((v1, v2))

    bmesh.ops.subdivide_edges(bm, edges=[edge], cuts=segments)

    bm.to_mesh(mesh)
    bm.free()

    pin_group = fiber.vertex_groups.new(name="Pin")
    last_idx = 1
    middle_indices = list(range(1, last_idx))

    pin_group.add(middle_indices, 0.0, 'REPLACE')
    if pin == 1: pin_group.add([0], 1.0, 'REPLACE')
    elif pin == 2: pin_group.add([0, last_idx], 1.0, 'REPLACE')

    sb_mod = fiber.modifiers.new(name="Softbody", type='SOFT_BODY')
    sb = sb_mod.settings
    sb.use_edge_collision = False
    sb.mass = 0.3
    sb.use_goal = True
    sb.vertex_group_goal = "Pin"
    sb.goal_default = 1.0

    sb.goal_min = 0.0
    sb.goal_max = 1.0
    sb.goal_spring = 0.999
    sb.goal_friction = 10.0

    sb.pull = 0.85
    sb.push = 0.85
    sb.bend = 0.05
    sb.friction = 2.5

    sb_mod.point_cache.frame_start = 1
    sb_mod.point_cache.frame_end = 100  #amount of frames physics simulated for

    return fiber

def add_fiber_thickness(fiber, thickness=0.0003):
    #wrap thickness around it
    mesh = fiber.data
    skin_mod = fiber.modifiers.new(name="Skin", type='SKIN')
    skin_mod.use_smooth_shade = True
    for v in mesh.skin_vertices[0].data:
        v.radius = (thickness, thickness)

    fiber.data.materials.append(get_fiber_mat())
    return fiber


def import_glb_grouped_at_point(filepath, target_location):
    existing_objects = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=filepath)
    imported_objects = [obj for obj in bpy.data.objects if obj not in existing_objects]

    # Create an Empty at the target location
    root_empty = bpy.data.objects.new("GLB_Root", None)
    root_empty.location = target_location
    root_empty.rotation_euler = (0, 0, math.radians(random.randint(0,360)))

    bpy.context.collection.objects.link(root_empty)

    # Parent top-level imported objects to the Empty
    for obj in imported_objects:
        if obj.parent is None:
            obj.parent = root_empty


def add_camera(num):
    bpy.ops.object.camera_add(location=(random.randint(-40, 40), random.randint(-40, 40), random.randint(1, 4)))
    camera = bpy.context.active_object

    camera.name = str(num)

    camera.rotation_euler = (math.radians(random.randint(60,90)), 0, 0)
    camera.data.angle = math.radians(66)


def configure_sky(node_sky):
    node_sky.sky_type = "MULTIPLE_SCATTERING"

    node_sky.sun_disc = True
    node_sky.sun_size = 0.00951
    node_sky.sun_intensity = 1.0
    node_sky.sun_elevation = math.radians(random.randint(8,90))
    node_sky.sun_rotation = math.radians(random.randint(0,360))

    node_sky.altitude = 100
    node_sky.air_density = random.uniform(0.5, 3.0)
    node_sky.aerosol_density = random.uniform(0.5, 3.0)
    node_sky.ozone_density = random.uniform(0.5, 3.0)

def render(amount = 5, cable_thickness = 0.0006, resolution_percentage = 100, cycles = 16, overhead = False, id_start = 0):
    # clear objects
    bpy.ops.wm.read_factory_settings(use_empty=True)

    #skybox
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("World")
        bpy.context.scene.world = world

    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links

    scene = bpy.context.scene

    nodes.clear()

    node_output = nodes.new(type="ShaderNodeOutputWorld")
    node_bg = nodes.new(type="ShaderNodeBackground")

    node_bg.inputs["Strength"].default_value = 1.0

    node_sky = nodes.new(type="ShaderNodeTexSky")

    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.inputs['Location'].default_value[2] = 2.0

    links.new(node_sky.outputs["Color"], node_bg.inputs["Color"])
    links.new(node_bg.outputs["Background"], node_output.inputs["Surface"])

    # ground plane
    bpy.ops.mesh.primitive_plane_add(size=500.0, location=(0.0, 0.0, 0.0))
    horizon_plane = bpy.context.active_object
    horizon_plane.name = "GroundPlaneHorizon"
    bpy.ops.mesh.primitive_plane_add(size=200.0, location=(0.0, 0.0, 0.0))
    plane = bpy.context.active_object
    plane.name = "GroundPlane"

    subdivision = plane.modifiers.new(name="Subdivision", type="SUBSURF")
    subdivision.subdivision_type = "SIMPLE"
    subdivision.levels = 6
    subdivision.render_levels = 6

    tex = bpy.data.textures.new(name="HillTexture", type="CLOUDS")
    tex.noise_scale = 14.0  # ~7x7 cycles across 100 m -> ~50 hills in center
    tex.noise_depth = 2  # subtle secondary undulation without clutter
    tex.noise_basis = "IMPROVED_PERLIN"

    displace = plane.modifiers.new(name="Displace", type="DISPLACE")
    displace.texture = tex
    displace.strength = 12.0  # ~+-6 m swing so 14 m hills don't look like needles
    displace.mid_level = 0.5
    displace.direction = "NORMAL"
    displace.texture_coords = "LOCAL"

    plane.modifiers.new(name="Collision", type='COLLISION')
    plane.collision.damping = 0.5
    plane.collision.thickness_outer = 0.01

    horizon_plane.modifiers.new(name="Collision", type='COLLISION')
    horizon_plane.collision.damping = 0.5
    horizon_plane.collision.thickness_outer = 0.01

    plane.data.materials.append(get_ground_mat(name = "ConcreteMat", texture_path = f"../../assets/{random.choices(
                        population = ["grass.jpg","concrete.jpg", "asphalt.jpg", "gravel.jpg"],
                        weights = [40, 10, 10, 10], k=1
                    )[0]}.jpg", size = 200, tiles_per_meter = 0.1))
    horizon_plane.data.materials.append(get_ground_mat(name = "GrassMat", texture_path = f"../../assets/{random.choices(
                        population = ["grass.jpg","concrete.jpg", "asphalt.jpg", "gravel.jpg"],
                        weights = [40, 10, 10, 10], k=1
                    )[0]}.jpg", size = 500, tiles_per_meter = 0.1))

    # add objects2
    for x in range(-5,5):
        for y in range(-5,5):
            if random.random() > 0.0 and not (x == 0 and y == 0):
                x_loc = x*10
                y_loc = y*10
                import_glb_grouped_at_point(
                    "../../assets/" + random.choices(
                        population = ["grass.glb","dead_tree.glb", "tree2.glb", "abandoned_house.glb", "house.glb", "barricade.glb", "fence.glb", "fence2.glb", "rock.glb", "rock2.glb", "tree3.glb", "tree.glb"],
                        weights = [50, 10, 10, 3, 3, 3, 3, 3, 3, 3, 10, 10], k=1
                    )[0],
                    (x_loc, y_loc, 0)
                )
                #bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0))


    # add cable
    cables = []
    for x in range(-5, 5):
        for y in range(-5, 5):
            for i in range(random.randint(2, 4)):
                x_loc = x * 10
                y_loc = y * 10
                cables.append(make_fiber((x_loc, y_loc, random.randint(0,5)),
                                         (x_loc + random.randint(-5,5), y_loc + random.randint(-5,5), random.randint(0,1)*5),
                                         pin=random.randint(0,2),
                                         num = len(cables)
                                         )
                              )
                # bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0))

    cables.append(make_fiber(pin = 1))
    bpy.context.view_layer.update()
    bpy.ops.ptcache.bake_all(bake=True)
    scene.frame_set(100)

    for cable in cables:
        add_fiber_thickness(cable, thickness=cable_thickness)


    # Add camera

    """bpy.ops.object.camera_add(location=(0, 0, 1.0))
    camera = bpy.context.active_object
    bpy.context.scene.camera = camera

    camera.rotation_euler = (math.radians(90), 0, 0)
    camera.data.angle = math.radians(66)"""
    #camera.data.clip_end = 40


    # Configure rendering
    scene.render.engine = 'CYCLES'
    scene.cycles.device = "GPU"

    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"

    prefs.refresh_devices()

    scene.render.resolution_percentage = resolution_percentage
    bpy.context.scene.cycles.max_bounces = 32
    bpy.context.scene.cycles.transparent_max_bounces = 32
    bpy.context.scene.cycles.transmission_bounces = 6
    scene.render.use_persistent_data = True 

    scene.render.resolution_x = 4656
    scene.render.resolution_y = 3496
    scene.cycles.samples = cycles
    scene.cycles.use_denoising = True
    scene.view_settings.exposure = -3.5

    if overhead:
        bpy.ops.object.camera_add(location=(0, 0, 100))
        camera = bpy.context.active_object
        bpy.context.scene.camera = camera

        camera.rotation_euler = (0, 0, 0)
        camera.data.angle = math.radians(100)

        scene.render.filepath = f"data/scene.png"
        bpy.ops.render.render(write_still=True)

    # Render :D
    for x in range(id_start, id_start+amount):
        add_camera(x)

    for obj in scene.objects:
        if obj.type == 'CAMERA':
            configure_sky(node_sky)
            bpy.context.scene.camera = obj
            scene.render.filepath = f"data/in{obj.name}.png"
            bpy.ops.render.render(write_still=True)

    # remove sky
    world.node_tree.nodes.clear()
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.render.image_settings.color_mode = 'BW'

    # white/black
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.samples = 16            
    scene.cycles.max_bounces = 8
    scene.cycles.transparent_max_bounces = 8

    true_mat = create_shadeless("TrueMat", (1, 1, 1, 1))
    false_mat = create_shadeless("FalseMat", (0, 0, 0, 1))

    for obj in scene.objects:
        if obj.type == 'MESH':
            mat = true_mat if obj.name.startswith("Fiber") else false_mat
            obj.data.materials.clear()
            obj.data.materials.append(mat)

    for obj in scene.objects:
        if obj.type == 'CAMERA':
            bpy.context.scene.camera = obj
            obj.data.clip_end = 10
            scene.render.filepath = f"data/out{obj.name}.png"
            bpy.ops.render.render(write_still=True)

            img = Image.open(f"data/out{obj.name}.png").convert("L")
            img_tf = img.point(lambda p: 255 if p > 10 else 0, mode='1')
            img_tf.save(f"data/out{obj.name}.png")


