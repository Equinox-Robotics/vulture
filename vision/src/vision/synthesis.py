import math
import bpy
import bmesh
import random
import mathutils
from mathutils import Vector, Euler
from PIL import Image


def get_fiber_mat(max_distance = 25, fade_range = 1):
    if "fiber_white" in bpy.data.materials:
        return bpy.data.materials["fiber_white"]

    mat = bpy.data.materials.new("fiber_white")

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    bsdf = nodes["Principled BSDF"]
    output = nodes["Material Output"]

    bsdf.inputs["Transmission Weight"].default_value = random.uniform(0.8, 1.0)
    bsdf.inputs["Base Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    bsdf.inputs["Roughness"].default_value = random.uniform(0.0, 0.5)
    bsdf.inputs["IOR"].default_value = 1.5

    cam_data = nodes.new(type='ShaderNodeCameraData')
    cam_data.location = (-400, 300)

    map_range = nodes.new(type='ShaderNodeMapRange')
    map_range.location = (-150, 300)
    map_range.clamp = True
    map_range.inputs['From Min'].default_value = max(0.0, max_distance - fade_range)
    map_range.inputs['From Max'].default_value = max_distance
    map_range.inputs['To Min'].default_value = 0.0
    map_range.inputs['To Max'].default_value = 1.0

    transparent = nodes.new(type='ShaderNodeBsdfTransparent')
    transparent.location = (100, -150)

    mix_shader = nodes.new(type='ShaderNodeMixShader')
    mix_shader.location = (350, 0)
    output.location = (550, 0)

    # Link everything together
    links.new(cam_data.outputs['View Distance'], map_range.inputs['Value'])
    links.new(map_range.outputs['Result'], mix_shader.inputs['Fac'])
    links.new(bsdf.outputs['BSDF'], mix_shader.inputs[1])
    links.new(transparent.outputs['BSDF'], mix_shader.inputs[2])
    links.new(mix_shader.outputs['Shader'], output.inputs['Surface'])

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

    subsurf_mod = fiber.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 1
    subsurf_mod.render_levels = 1

    return fiber


import bpy
import math
import os
import random
from mathutils import Vector


def load_glb_templates(filepaths, asset_root = "../../assets/"):
    templates = {}
    for filepath in filepaths:
        existing = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=asset_root+filepath)
        imported = [o for o in bpy.data.objects if o not in existing]

        # Take them out of the scene so they aren't rendered or hit by raycasts
        for obj in imported:
            for coll in list(obj.users_collection):
                coll.objects.unlink(obj)
            obj.use_fake_user = True

        key = os.path.splitext(os.path.basename(filepath))[0]
        templates[key] = imported
    return templates


def get_ground_z(x, y, ground=None, start_z=100.0):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    origin = Vector((x, y, start_z))
    down = Vector((0, 0, -1))

    while True:
        hit, location, _, _, obj, _ = bpy.context.scene.ray_cast(depsgraph, origin, down)
        if not hit:
            return None
        obj = obj.original
        if (obj == ground) if ground else not obj.get("placed_glb"):
            return location.z
        origin = location + down * 0.001      # pass through and keep going

def ground_height(x, y, ground):
    z = get_ground_z(x, y, ground)
    return max(z or 0.0, 0.0)

def place_glb(template, target_xy, name, ground=None):
    x, y = target_xy
    z = get_ground_z(x, y, ground)
    if z is None:
        z=0

    collection = bpy.context.collection
    root = bpy.data.objects.new(f"{name}_root", None)
    root.location = (x, y, z)
    root.rotation_euler.z = random.uniform(0, 2 * math.pi)
    root["placed_glb"] = True
    collection.objects.link(root)


    copies = {obj: obj.copy() for obj in template}

    for original, new in copies.items():
        new.use_fake_user = False
        new["placed_glb"] = True
        new.parent = copies.get(original.parent, root)
        if new.type == "MESH":
            new.name = name

        collection.objects.link(new)

    return root


def add_camera(num, ground):
    x = random.randint(-40, 40)
    y= random.randint(-40, 40)
    z_min = int(ground_height(x, y, ground))
    location = (x, y, random.randint(z_min, z_min+5))
    rotation = (math.radians(random.randint(60,90)), 0, math.radians(random.randint(0,360)))

    bpy.ops.object.camera_add(location=location)
    camera = bpy.context.active_object

    camera.name = str(num)

    camera.rotation_euler = rotation
    camera.data.angle = math.radians(66)

    return location, rotation

def random_point_near_camera(cam_location, cam_rotation, vicinity=10.0,
                             spread_deg=180.0, min_dist=0.0):

    # the camera's "right" axis gives a heading even when it looks straight down
    right = Euler(cam_rotation, "XYZ").to_matrix() @ Vector((1, 0, 0))
    yaw = math.atan2(right.y, right.x)

    angle = yaw + math.radians(random.uniform(-spread_deg / 2, spread_deg / 2))
    # sqrt spreads points evenly by area instead of bunching them near the camera
    dist = math.sqrt(random.uniform(min_dist ** 2, vicinity ** 2))

    point = Vector((
        cam_location[0] - math.sin(angle) * dist,
        cam_location[1] + math.cos(angle) * dist,
        cam_location[2],
    ))
    return point, yaw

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

def render(amount = 5, cable_thickness = 0.0003, resolution_percentage = 100, cycles = 16, overhead = False, id_start = 0):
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
                        population = ["grass","concrete", "asphalt", "gravel", "dirt"],
                        weights = [40, 10, 10, 10, 10], k=1
                    )[0]}.jpg", size = 200, tiles_per_meter = 0.1))
    horizon_plane.data.materials.append(get_ground_mat(name = "GrassMat", texture_path = f"../../assets/{random.choices(
                        population = ["grass","concrete", "asphalt", "gravel", "pond", "dirt"],
                        weights = [40, 10, 10, 10, 20, 10], k=1
                    )[0]}.jpg", size = 500, tiles_per_meter = 0.1))

    objects = load_glb_templates(["abandoned_house.glb",
                                  "barricade.glb",
                                  "dead_tree.glb",
                                  "fence.glb",
                                  "fence2.glb",
                                  "house.glb",
                                  "rock.glb",
                                  "rock2.glb",
                                  "telephone_pole.glb",
                                  "tree.glb",
                                  "tree2.glb",
                                  "tree3.glb",
                                  "grass.glb",
                                  "dry_grass.glb",
                                  "barbed_wire.glb",
                                  "barbed_wire2.glb",
                                  "brick_wall.glb",
                                  "lamp_post.glb",
                                  "car.glb"],  asset_root = "../../assets/")
    for x in range(-10,10):
        for y in range(-10,10):
            if random.random() > 0.8 and not (x == 0 and y == 0):
                x_loc = x*5
                y_loc = y*5
                place_glb(
                    objects[random.choices(
                        population = ["abandoned_house",
                                      "barricade",
                                      "dead_tree",
                                      "fence",
                                      "fence2",
                                      "house",
                                      "rock",
                                      "rock2",
                                      "telephone_pole",
                                      "tree",
                                      "tree2",
                                      "tree3",
                                      "lamp_post",
                                      "car",
                                      "barbed_wire",
                                      "barbed_wire2",
                                      "brick_wall"],
                        weights = [2, 2, 2, 2, 2, 2, 3, 3, 3, 5, 5, 5, 1, 1, 3, 3, 1], k=1
                    )[0]],
                    (x_loc, y_loc),
                    name= f"not_transparent",
                    ground = plane
                )
                print(f"Placed object at {x_loc}, {y_loc}")
    # add objects2
    for x in range(-10,10):
        for y in range(-10,10):
            if random.random() > 0.5 and not (x == 0 and y == 0):
                x_loc = x*5
                y_loc = y*5
                place_glb(
                    objects[random.choices(
                        population = ["grass", "dry_grass"],
                        weights = [5,2], k=1
                    )[0]],
                    (x_loc, y_loc),
                    name = f"transparent",
                    ground = plane
                )
                print(f"Placed object at {x_loc}, {y_loc}")
                #bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0))

    locations = []
    rotations = []
    for x in range(id_start, id_start+amount):
        location, rotation = add_camera(x, plane)
        locations.append(location)
        rotations.append(rotation)

    # add cable
    cables = []
    for x in range(-10, 10):
        for y in range(-10, 10):
            for i in range(random.randint(0, 2)):
                x_loc = x * 5
                y_loc = y * 5
                z_min = ground_height(x_loc, y_loc, plane)
                cables.append(make_fiber((x_loc, y_loc, z_min + random.randint(0,5)),
                                         (x_loc + random.randint(-5,5), y_loc + random.randint(-5,5), z_min + random.randint(0,1)*5),
                                         pin=random.randint(0,2),
                                         num = len(cables)
                                         )
                              )
                # bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 0))
                print(f"Placed cable at {x_loc}, {y_loc}")

    for c in range(len(locations)):
        if random.random() > 0.5:
            location = locations[c]
            rotation = rotations[c]
            for x in range(random.randint(0,3)):
                cables.append(make_fiber(start = random_point_near_camera(location, rotation, vicinity=5.0, spread_deg=180.0, min_dist=0.0)[0],
                                        end = random_point_near_camera(location, rotation, vicinity=5.0, spread_deg=180.0, min_dist=0.0)[0],
                                        pin = random.randint(0,2),
                                        num = len(cables)
                                        )
                            )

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
    prefs.compute_device_type = "OPTIX"

    prefs.refresh_devices()

    scene.render.resolution_percentage = resolution_percentage
    bpy.context.scene.cycles.max_bounces = 32
    bpy.context.scene.cycles.transparent_max_bounces = 32
    bpy.context.scene.cycles.transmission_bounces = 6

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

    for obj in scene.objects:
        if obj.type == 'CAMERA':
            configure_sky(node_sky)
            bpy.context.scene.camera = obj
            scene.render.filepath = f"data/raw/in{obj.name}.png"
            bpy.ops.render.render(write_still=True)

    # remove sky
    world.node_tree.nodes.clear()
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.render.image_settings.color_mode = 'BW'

    # white/black
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "FLAT"
    shading.color_type = "OBJECT"
    shading.show_shadows = False
    shading.show_cavity = False
    shading.show_object_outline = False
    scene.display.render_aa = "16"  # helps catch very thin cables
    scene.world.color = (0, 0, 0)  # black background
    scene.render.dither_intensity = 0.0

    for obj in list(scene.objects):
        if obj.type != "MESH":
            continue
        if obj.name.startswith("transparent"):
            bpy.data.objects.remove(obj, do_unlink=True)
        else:
            obj.color = (1, 1, 1, 1) if obj.name.startswith("Fiber") else (0, 0, 0, 1)

    for obj in scene.objects:
        if obj.type == "CAMERA":
            scene.camera = obj
            obj.data.clip_end = 20
            path = f"data/raw/out{obj.name}.png"
            scene.render.filepath = path
            bpy.ops.render.render(write_still=True)

            img = Image.open(path).convert("L")
            img.point(lambda p: 255 if p > 10 else 0, mode="1").save(path)


