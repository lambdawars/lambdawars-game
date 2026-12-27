from core.units import CoverSpot
from vmath import Vector, AngleVectors
from core.buildings import CreateDummy
from wars_game.buildings.dynmountableturret import UnitDynMountableTurret, WarsDynMountTurretInfo
from entities import entity, DENSITY_NONE, DENSITY_GAUSSIANECLIPSE


# TODO: Make different from the combine one
@entity('rebels_mountableturret', networked=True)
class UnitRebelsMountableTurret(UnitDynMountableTurret):
    def __init__(self):
        super(UnitRebelsMountableTurret, self).__init__()

        self.SetEnterOffset(Vector(-64, 0, 0))

    if isserver:
        def Spawn(self):
            super().Spawn()

            self.skin = 1

    def OnNewModel(self):
        super().OnNewModel()

        self.SetCollisionBounds(Vector(-23.0, -42.5, -41.5), Vector(16.0, 47.5, 20.3))

    def GetTracerType(self): return "AR2Tracer"

    autoconstruct = False
    aimtype = UnitDynMountableTurret.AIMTYPE_POSE
    barrelattachmentname = 'muzzle'
    ammotype = 'AR2'
    firesound = 'Weapon_FuncTank.Single'
    muzzleoptions = 'COMBINE muzzle'
    customeyeoffset = Vector(0, 0, 24)
    blockdensitytype = DENSITY_NONE


class MountableTurretInfo(WarsDynMountTurretInfo):
    # Info
    name = "rebels_mountableturret"
    cls_name = "rebels_mountableturret"
    displayname = "#BuildRebMountTurret_Name"
    description = "#BuildRebMountTurret_Description"
    modelname = 'models/props_combine/bunker_gun01.mdl'
    image_name = "vgui/rebels/buildings/build_reb_mountgun.vmt"
    image_dis_name = "vgui/rebels/buildings/build_reb_mountgun_dis.vmt"
    health = 200
    buildtime = 24.0
    costs = [[('requisition', 20)], [('kills', 4)]]
    techrequirements = ['build_reb_munitiondepot']
    attributes = ['defence', 'ar1']
    zoffset = 28.0
    population = 0
    # Manpoint dictates how far away the rebel needs to be to man the gun.
    manpoint = Vector(-42, 0, 0)
    sound_death = 'build_reb_mturret_explode'
    viewdistance = 192

    abilities = {
        8: 'cancel',
    }
    dummies = [
        CreateDummy(
            offset=Vector(6, -2.5, -39.5),
            modelname='models/pg_props/pg_buildings/rebels/pg_rebel_mountableturret.mdl',
            idleactivity='ACT_IDLE',
            constructionactivity='ACT_CONSTRUCTION',
            explodeactivity='ACT_EXPLODE',
            mins=Vector(-29, -40, -2),
            maxs=Vector(10, 50, 50),
            viewdistance=192,
            blocknavareas=False,
            blockdensitytype=DENSITY_GAUSSIANECLIPSE,
        ),
    ]
    cover_spots = [
        CoverSpot(offset=Vector(-50, -48, 24)),
        CoverSpot(offset=Vector(-44, 48, 24)),
    ]

    # Ability
    def UpdateParticleEffects(self, inst, targetpos):
        inst.SetControlPoint(0, targetpos)
        inst.SetControlPoint(1, self.unit.GetTeamColor() if self.unit else Vector(0, 1, 0))
        inst.SetControlPoint(2, Vector(1216, 0, 0))
        forward = Vector()
        AngleVectors(self.targetangle, forward)
        inst.SetControlPoint(3, targetpos + forward * 32.0)

    infoparticles = ['cone_of_fire']

    class AttackTurret(WarsDynMountTurretInfo.AttackTurret):
        damage = 20
        attackspeed = 0.1
        attributes = ['ar1']
        maxrange = 1152.0

    attacks = 'AttackTurret'


class DestroyHQMountableTurretInfo(MountableTurretInfo):
    name = "destroyhq_reb_mountableturret"
    techrequirements = ['build_reb_munitiondepot_destroyhq']


class OverrunMountableTurretInfo(MountableTurretInfo):
    name = "overrun_reb_mountableturret"
    techrequirements = ['or_tier2_research']
    hidden = True
    costs = [('kills', 30)]


class MountableTurretCharInfo(MountableTurretInfo):
    name = 'char_mountableturret'
    techrequirements = []
    costs = []
    rechargetime = 90.0
