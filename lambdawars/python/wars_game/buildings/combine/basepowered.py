""" Building that requires power. 

Must be placed near a power generator to function.
"""
from srcbase import RenderMode_t
from vmath import Vector
from utils import UTIL_EntitiesInSphere
from core.buildings import WarsBuildingInfo, UnitBaseBuilding as BaseClass
from core.units import CreateUnitList, UnitListObjectField, unitlistpertype, GetUnitInfo
from core.dispatch import receiver
from core.signals import prelevelinit
from fields import BooleanField
from entities import entity
from particles import PATTACH_POINT_FOLLOW, PATTACH_ABSORIGIN_FOLLOW

if isclient:
    from entities import DataUpdateType_t
else:
    from particles import PrecacheParticleSystem, DispatchParticleEffect

from collections import defaultdict

# List of buildings that require a nearby powergenerator
poweredlist = CreateUnitList()

POWER_GENERATOR_TYPES = ('build_comb_powergenerator', 'build_comb_powergenerator_big')

# Power generator building
if isclient:
    @receiver(prelevelinit)
    def LevelInit(sender, **kwargs):
        PowerGeneratorBuilding.showpoweroverlaycount = defaultdict(lambda: 0)


@entity('build_comb_powergenerator', networked=True)
class PowerGeneratorBuilding(BaseClass):
    def UpdateOnRemove(self):
        if isclient:
            if self.poweroverlay_owner is not None:
                self.DisableAllPowerOverlays(self.poweroverlay_owner)
                self.poweroverlay_owner = None
            self.DisablePowerOverlay()

        if isserver:
            # Notify powered buildings in range (only needed if alive, otherwise already done in Event_Killed)
            if self.IsAlive():
                self.UpdatePoweredBuildings(self.GetOwnerNumber())
        else:
            if self.bluestromfx:
                self.ParticleProp().StopEmission(self.bluestromfx)
                self.bluestromfx = None

        # ALWAYS CHAIN BACK!
        super().UpdateOnRemove()

    if isserver:
        def Precache(self):
            super().Precache()

            PrecacheParticleSystem('pg_blue_strom')
            PrecacheParticleSystem('pg_generator_ex')
            PrecacheParticleSystem('power_radius')

        def UpdatePoweredBuildings(self, owner):
            for p in poweredlist[owner]:
                p.UpdatePoweredState()

        def OnConstructed(self):
            super().OnConstructed()

            # Notify powered buildings in range
            self.UpdatePoweredBuildings(self.GetOwnerNumber())

        def DestructThink(self):
            """ Think function that is supposed to destruct/explode us in some cool way."""
            DispatchParticleEffect('pg_generator_ex', PATTACH_POINT_FOLLOW, self, 'root')

            super().DestructThink()

        def Event_Killed(self, info):
            super().Event_Killed(info)

            self.UpdatePoweredBuildings(self.GetOwnerNumber())

        def OnChangeOwnerNumber(self, old_owner):
            super().OnChangeOwnerNumber(old_owner)

            # Update old and new owners
            self.UpdatePoweredBuildings(old_owner)
            self.UpdatePoweredBuildings(self.GetOwnerNumber())

    if isclient:
        def OnDataChanged(self, type):
            super().OnDataChanged(type)

            if type == DataUpdateType_t.DATA_UPDATE_CREATED:
                self.bluestromfx = self.ParticleProp().Create("pg_blue_strom", PATTACH_POINT_FOLLOW, 'root')

        def ExplodeHandler(self, event):
            if self.bluestromfx:
                self.ParticleProp().StopEmission(self.bluestromfx)
                self.bluestromfx = None
            super().ExplodeHandler(event)

        # Power overlays, show the range of each power generator
        poweroverlay = None
        poweroverlay_owner = None
        showpoweroverlaycount = defaultdict(lambda: 0)

        def EnablePowerOverlay(self):
            if self.poweroverlay:
                return
            powerrange = self.unitinfo.powerrange
            self.poweroverlay = self.ParticleProp().Create("power_radius", PATTACH_ABSORIGIN_FOLLOW, -1, Vector(0, 0, 4))
            self.poweroverlay.SetControlPoint(1, self.GetTeamColor())
            self.poweroverlay.SetControlPoint(2, Vector(powerrange, 0, 0))

        def DisablePowerOverlay(self):
            if not self.poweroverlay:
                return
            self.ParticleProp().StopEmission(self.poweroverlay, False, False, True)
            self.poweroverlay = None

        @staticmethod
        def EnableAllPowerOverlays(ownernumber):
            if PowerGeneratorBuilding.showpoweroverlaycount[ownernumber]:
                PowerGeneratorBuilding.showpoweroverlaycount[ownernumber] += 1
                return

            PowerGeneratorBuilding.showpoweroverlaycount[ownernumber] += 1

            for gentype in POWER_GENERATOR_TYPES:
                for powergen in unitlistpertype[ownernumber][gentype]:
                    powergen.EnablePowerOverlay()

        @staticmethod
        def DisableAllPowerOverlays(ownernumber):
            count = PowerGeneratorBuilding.showpoweroverlaycount[ownernumber]
            if count <= 0:
                return
            count -= 1
            PowerGeneratorBuilding.showpoweroverlaycount[ownernumber] = count
            if count > 0:
                return

            for gentype in POWER_GENERATOR_TYPES:
                for powergen in unitlistpertype[ownernumber][gentype]:
                    powergen.DisablePowerOverlay()

        def OnChangeOwnerNumber(self, old_owner):
            super().OnChangeOwnerNumber(old_owner)

            if self.poweroverlay_owner is not None:
                self.DisableAllPowerOverlays(self.poweroverlay_owner)
                self.poweroverlay_owner = self.GetOwnerNumber()
                self.EnableAllPowerOverlays(self.poweroverlay_owner)

        def OnSelected(self, player):
            super().OnSelected(player)

            if self.poweroverlay_owner is not None:
                self.DisableAllPowerOverlays(self.poweroverlay_owner)
            self.poweroverlay_owner = self.GetOwnerNumber()
            self.EnableAllPowerOverlays(self.poweroverlay_owner)

        def OnDeSelected(self, player):
            super().OnDeSelected(player)

            if self.poweroverlay_owner is not None:
                self.DisableAllPowerOverlays(self.poweroverlay_owner)
                self.poweroverlay_owner = None

    autoconstruct = False
    bluestromfx = None
    customeyeoffset = Vector(0, 0, 60)
    nav_radius_obstacle_mode = True
    nav_radius_obstacle_scale = 0.65


class PoweredGeneratorInfo(WarsBuildingInfo):
    name = 'build_comb_powergenerator'
    displayname = '#BuildCombPowGen_Name'
    description = '#BuildCombPowGen_Description'
    image_name = 'vgui/combine/buildings/build_comb_powergenerator'
    cls_name = 'build_comb_powergenerator'
    modelname = 'models/pg_props/pg_buildings/combine/pg_combine_power_generator.mdl'
    explodemodel = 'models/pg_props/pg_buildings/combine/pg_combine_power_generator_des.mdl'
    idleactivity = 'ACT_IDLE'
    explodeactivity = 'ACT_EXPLODE'
    constructionactivity = 'ACT_CONSTRUCTION'
    costs = [('requisition', 15)]
    resource_category = 'economy'
    health = 250
    buildtime = 10.0
    generateresources = {'type': 'power', 'amount': 1, 'interval': 20}
    powerrange = 768.0
    infoparticles = ['power_radius']
    particleradius = powerrange
    particleoffset = Vector(0, 0, 16.0)
    sound_select = 'build_comb_powergenerator'
    sound_death = 'build_comb_gen_destroy'
    abilities = {
        8: 'cancel',
    }
    sai_hint = WarsBuildingInfo.sai_hint | set(['sai_building_powergen'])
    requirerotation = False


class PoweredGeneratorBigInfo(PoweredGeneratorInfo):
    name = 'build_comb_powergenerator_big'
    displayname = '#BuildCombPowGenBig_Name'
    description = '#BuildCombPowGenBig_Description'
    generateresources = {'type': 'power', 'amount': 5.0, 'interval': 1.5}
    health = 350
    scale = 1.5
    buildtime = 45.0
    powerrange = 1024.0
    particleradius = powerrange
    costs = [('requisition', 40), ('power', 40)]
    techrequirements = ['build_comb_armory']
    sai_hint = WarsBuildingInfo.sai_hint | set(['sai_building_powergen_big'])


class PoweredGeneratorScrapInfo(WarsBuildingInfo):
    name = 'build_comb_powergenerator_scrap'
    cls_name = 'build_comb_powergen_scrap'
    displayname = '#BuildCombPowGenScrap_Name'
    description = '#BuildCombPowGenScrap_Description'
    image_name = 'vgui/combine/buildings/build_comb_scrap_energy_generator'
    modelname = 'models/pg_props/pg_buildings/combine/pg_scrap_power_generator.mdl'
    explodemodel = 'models/pg_props/pg_buildings/combine/pg_scrap_power_generator_des.mdl'
    scale = 1.0
    generateresources = {'type': 'power', 'amount': 1.0, 'interval': 2.0}
    splitgeneratedresources = True
    idleactivity = 'ACT_IDLE'
    constructionactivity = 'ACT_CONSTRUCTION'
    explodeactivity = 'ACT_EXPLODE'
    health = 450
    buildtime = 20.0
    costs = [('requisition', 40)]
    resource_category = 'economy'
    viewdistance = 896
    abilities = {
        8: 'cancel',
    }
    sound_work = 'combine_power_generator_working'
    sound_select = 'build_comb_energycell'
    sound_death = 'build_comb_battery_destroy'
    explodeparticleeffect = 'pg_scrap_generator_ex'
    explodeparticleoffset = Vector(0, 0, 100)
    explodeshake = (2, 10, 2, 512)  # Amplitude, frequence, duration, radius
    sai_hint = WarsBuildingInfo.sai_hint | set(['sai_building_powergenscrap'])
    exclude_from_testsuites = {'placebuildings'}
    requirenavmesh = False
    require_walkable_navmesh = False
    requirerotation = False

    # Placing code
    targetunitinfo = 'scrap_marker'
    lastbuildtarget = None

    def IsValidBuildingTarget(self, building):
        # Non solid scrap markers are claimed.
        return building.IsSolid()

    def GetTargetBuilding(self, pos):
        """ Tries to find a target candidate building at the specified position. """
        targetunitinfo = GetUnitInfo(self.targetunitinfo)
        if not targetunitinfo:
            return None

        foundtarget = None
        targets = UTIL_EntitiesInSphere(1024, pos, 64.0, 0)
        for target in targets:
            if not target or not target.IsUnit():
                continue

            testunitinfo = target.unitinfo
            if not issubclass(testunitinfo, targetunitinfo):
                continue

            if not self.IsValidBuildingTarget(target):
                continue

            foundtarget = target
            break

        return foundtarget

    def IsValidPosition(self, pos):
        self.lastbuildtarget = self.GetTargetBuilding(pos)
        return self.lastbuildtarget is not None

    if isserver:
        def DoAbility(self):
            validposition = self.IsValidPosition(self.targetpos)
            if not validposition:
                self.Cancel(cancelmsg='#Ability_InvalidPosition', debugmsg=self.debugvalidposition)
                return
            if not self.lastbuildtarget:
                self.Cancel(cancelmsg='#Ability_InvalidTarget', debugmsg=self.debugvalidposition)
                return
            self.targetpos = self.lastbuildtarget.GetAbsOrigin()
            super().DoAbility()

    if isclient:
        def GetPreviewPosition(self, groundpos):
            self.lastbuildtarget = self.GetTargetBuilding(groundpos)
            if not self.lastbuildtarget:
                return super().GetPreviewPosition(groundpos)

            return self.lastbuildtarget.GetAbsOrigin()

    def PlaceObject(self):
        object = super().PlaceObject()
        if object:
            object.ClaimScrapMarker(self.lastbuildtarget)
        return object


# Base building for powered buildings
class BasePoweredBuilding(object):
    def Precache(self):
        super().Precache()

        self.PrecacheScriptSound("combine_power_on")
        self.PrecacheScriptSound("combine_power_off")

    def Spawn(self):
        super().Spawn()

        self.poweredlisthandle.Enable()

        if isserver:
            self.UpdatePoweredState()
        else:
            self.OnPoweredChanged()

    def UpdateOnRemove(self):
        super().UpdateOnRemove()

        self.poweredlisthandle.Disable()

    if isserver:
        def UpdatePoweredState(self):
            if self.health <= 0:
                return

            self.powered = self.unitinfo.IsPoweredAt(self.GetAbsOrigin(), self.GetOwnerNumber())
            self.OnPoweredChanged()

        def OnChangeOwnerNumber(self, oldownernumber):
            super().OnChangeOwnerNumber(oldownernumber)
            if self.poweredlisthandle.disabled:
                return
            self.UpdatePoweredState()

    if isclient:
        def OnConstructionStateChanged(self):
            super().OnConstructionStateChanged()

            if self.constructionstate == self.BS_CONSTRUCTED:
                self.UpdatePoweredVisuals()

    def UpdatePoweredVisuals(self):
        if self.powered:
            self.SetRenderMode(RenderMode_t.kRenderNormal)
            self.SetRenderAlpha(255)
            self.SetRenderColor(255, 255, 255)
        else:
            self.SetRenderMode(RenderMode_t.kRenderTransColor)
            self.SetRenderAlpha(255)
            self.SetRenderColor(76, 76, 76)

    def OnPoweredChanged(self):
        if self.oldpowered == self.powered:
            return

        self.oldpowered = self.powered

        self.UpdatePoweredVisuals()
        if isserver:
            self.EmitSound("combine_power_on" if self.powered else "combine_power_off")

    poweredlisthandle = UnitListObjectField(poweredlist)
    oldpowered = False
    powered = BooleanField(value=False, networked=True, clientchangecallback='OnPoweredChanged')


class BaseFactoryPoweredBuilding(BasePoweredBuilding):
    if isserver:
        def OnPoweredChanged(self):
            super().OnPoweredChanged()
            self.onhold = not self.powered


class PoweredBuildingInfo(WarsBuildingInfo):
    sai_hint = WarsBuildingInfo.sai_hint | set(['sai_building_powered'])

    @staticmethod
    def IsPoweredAt(pos, ownernumber):
        # Check nearby a power generator
        for gentype in POWER_GENERATOR_TYPES:
            for p in unitlistpertype[ownernumber][gentype]:
                if p.constructionstate != p.BS_CONSTRUCTED or p.IsMarkedForDeletion():
                    continue
                if not p.IsAlive():
                    continue
                if p.GetAbsOrigin().DistTo(pos) < p.unitinfo.powerrange:
                    return True

        return False

    def IsValidPosition(self, pos):
        if not self.IsPoweredAt(pos, self.ownernumber):
            self.cancelmsg_invalidposition = '#Ability_InvalidPositionNoPower'
            return False
        return super().IsValidPosition(pos)

    if isclient:
        def CreateVisuals(self):
            super().CreateVisuals()

            PowerGeneratorBuilding.EnableAllPowerOverlays(self.ownernumber)

        def ClearVisuals(self):
            super().ClearVisuals()

            PowerGeneratorBuilding.DisableAllPowerOverlays(self.ownernumber)
