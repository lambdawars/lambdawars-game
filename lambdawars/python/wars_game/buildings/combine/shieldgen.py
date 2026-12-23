from srcbase import SOLID_OBB, DMG_SHOCK
from vmath import VectorNormalize, VectorAngles, AngleVectors, QAngle, Vector, VectorYawRotate, DotProduct

from core.buildings import WarsBuildingInfo, UnitBaseBuilding as BaseClass
from .basepowered import PoweredBuildingInfo, BasePoweredBuilding
from core.abilities import AbilityUpgrade
from fields import IntegerField, FloatField
from entities import entity, SF_TRIGGER_ALLOW_NPCS
from playermgr import ListAlliesOfOwnerNumber, relationships
if isserver:
    from entities import gEntList, CTriggerMultiple as BaseClassShield, CreateEntityByName, DispatchSpawn, CTakeDamageInfo, DoSpark, SpawnBlood, D_LI, FL_EDICT_ALWAYS, FClassnameIs
    from utils import UTIL_SetSize, UTIL_Remove
else:
    from entities import DataUpdateType_t, C_BaseTrigger as BaseClassShield
    from te import FXCube
    from playermgr import GetOwnerTeamColor

# Shield
@entity('comb_shield', networked=True)
class CombineShield(BaseClassShield):
    if isserver:
        def Spawn(self):
            self.AddSpawnFlags( SF_TRIGGER_ALLOW_NPCS )
            self.Precache()
            self.touchinglist = []
            
            super().Spawn()
            
            self.SetSolid(SOLID_OBB)
            self.SetThink(self.ForceThink, gpGlobals.curtime, 'ForceThink')
            
        def UpdateOnRemove(self):
            super().UpdateOnRemove()
            
            if self.gen1:
                self.gen1.RemoveLink(self)
            if self.gen2:
                self.gen2.RemoveLink(self)
        
        def UpdateTransmitState(self):
            return self.SetTransmitState( FL_EDICT_ALWAYS )
        
        # TODO: Should put this in the unit ai. The movement code will try to zero out the velocity.
        def StartTouch(self, entity):
            dir = Vector()
            AngleVectors(self.GetAbsAngles(), dir)
            VectorYawRotate(dir, 90.0, dir)
            entities = ("grenade_frag", "grenade_smoke", "grenade_stun", "grenade_energy", 'prop_combine_ball', 'wars_barrel')
            for entity1 in entities: 
                if FClassnameIs(entity, entity1): 
                    if relationships[(self.GetOwnerNumber(), entity.GetOwnerNumber())] != D_LI: 
                        dirent = entity.GetStepOrigin() - self.GetAbsOrigin()
                        VectorNormalize(dirent)
                        dot = DotProduct(dir, dirent)

                        if dot < 0.0:
                            VectorYawRotate(dir, 180.0, dir)
                
                        self.touchinglist.append( (entity.GetHandle(), dir) )
                        self.PushEntityImpulse(entity, dir)
                    return

            if not entity.IsUnit() or entity.isbuilding or entity.IRelationType(self) == D_LI: 
                return
            
            if entity.unitinfo.name == 'unit_headcrabcanister':
                return

            # Use steporigin since the abs origin might already be passed the forcefield
            dirent = entity.GetStepOrigin() - self.GetAbsOrigin()
            VectorNormalize(dirent)
            dot = DotProduct(dir, dirent)

            if dot < 0.0:
                VectorYawRotate(dir, 180.0, dir)
            
            self.touchinglist.append( (entity.GetHandle(), dir) )
            self.PushEntity(entity, dir)
            
        def EndTouch(self, entity):
            for i in self.touchinglist:
                if i[0] == entity:
                    self.touchinglist.remove(i)
                    break
                    
        def PushEntityImpulse(self, entity, dir):
            if hasattr(entity, 'DispatchEvent'):
                entity.DispatchEvent('OnForceField', self)
            speed = 750
            if FClassnameIs(entity, "grenade_energy"): 
                dir *= 0.25
            elif FClassnameIs(entity, "prop_combine_ball"): 
                dir *= 5.0
                self.PushEntity(entity, dir)
            entity.SetGroundEntity(None)
               
            entity.ApplyAbsVelocityImpulse(dir * speed + Vector(1, 1, 0.0)) 
            
            dir = Vector()
            dir.Random(-1.0, 1.0)
            DoSpark(entity, entity.GetAbsOrigin(), 100, 100, True, dir)
        def PushEntity(self, entity, dir):
            if hasattr(entity, 'DispatchEvent'):
                entity.DispatchEvent('OnForceField', self)
                
            speed = 750.0
            entity.SetGroundEntity(None)
           
            entity.SetAbsVelocity(dir * speed + Vector(0, 0, 250.0))
            
            damage = 6.0
            info = CTakeDamageInfo(self, self.gen1, damage, DMG_SHOCK)
            entity.TakeDamage(info)
            
            SpawnBlood(entity.GetAbsOrigin(), Vector(0,0,1), entity.BloodColor(), damage)
            dir = Vector()
            dir.Random(-1.0, 1.0)
            DoSpark(entity, entity.GetAbsOrigin(), 100, 100, True, dir)
            
            drain = self.drainperentity * self.pushfrequency
            if self.gen1:
                self.gen1.DrainEnergy(drain)
            if self.gen2:
                self.gen2.DrainEnergy(drain)

        def ForceThink(self):
            self.touchinglist = [i for i in self.touchinglist if i[0]]
            for i in list(self.touchinglist):
                ent = i[0].Get()
                if ent:
                    self.PushEntity(ent, i[1])
            if not self.gen1 or not self.gen2 or self.gen1.energy <= 0 or self.gen2.energy <= 0:
                self.OutOfEnergy()
                return
            self.SetNextThink(gpGlobals.curtime + self.pushfrequency, 'ForceThink')
            
        def OutOfEnergy(self):
            if self.gen1 and self.gen2:
                overloadtime = gpGlobals.curtime + self.overloaddelay
                if self.gen1.energy <= 0:
                    self.gen1.overloadendtime = overloadtime
                if self.gen2.energy <= 0:
                    self.gen2.overloadendtime = overloadtime
                self.gen1.AddDelayedLink(self.gen2, self.overloaddelay)
            self.Remove()
            
        gen1 = None
        gen2 = None
        overloaddelay = 5.0
    else:
        def _CreateShieldMesh(self, c):
            if self.mesh:
                self.mesh.Destroy()
                self.mesh = None
            mins = self.WorldAlignMins()
            maxs = self.WorldAlignMaxs()
            mins.y = -2.0
            maxs.y = 2.0
            r, g, b = c.r() / 255.0, c.g() / 255.0, c.b() / 255.0
            m = max(r, g, b)
            if m > 0.0:
                color = Vector(r / m, g / m, b / m)
            else:
                color = Vector(1.0, 1.0, 1.0)
            self.mesh = FXCube("effects/combineshield/comshieldwall_teamcolor", color, mins, maxs, self.GetAbsOrigin(), self.GetAbsAngles())
            self._lastcolor = (c.r(), c.g(), c.b())

        def ClientThink(self):
            c = GetOwnerTeamColor(self.GetOwnerNumber())
            rgb = (c.r(), c.g(), c.b())
            if rgb != self._lastcolor:
                self._CreateShieldMesh(c)
            self.SetNextClientThink(gpGlobals.curtime + 0.25)

        def OnDataChanged(self, type):
            super().OnDataChanged(type)
            
            if type == DataUpdateType_t.DATA_UPDATE_CREATED:
                self._CreateShieldMesh(GetOwnerTeamColor(self.GetOwnerNumber()))
                self.SetNextClientThink(gpGlobals.curtime + 0.25)
            
        def UpdateOnRemove(self):
            super().UpdateOnRemove()
            if self.mesh:
                self.mesh.Destroy()
                self.mesh = None
            
        mesh = None
        _lastcolor = None
    
    pushfrequency = FloatField(value=0.10)
    drainperentity = IntegerField(value=15)
                    
# Forcefield Generator. Between nearby generators a forcefield is created.
@entity('build_comb_shieldgen', networked=True)
class CombineShieldGenerator(BaseClass):
    autoconstruct = False
    
    def __init__(self):
        super().__init__()

        self.links = []
        self.delayedlinks = []

    def RemoveLink(self, link):
        if link in self.links:
            self.links.remove(link)
        
    if isserver:
        def UpdateOnRemove(self):
            super().UpdateOnRemove()
            
            self.DestroyAllLinks()
            
        def Precache(self):
            super().Precache()
            self.PrecacheScriptSound('DoSpark')
            
        def OnConstructed(self):
            super().OnConstructed()
            self.LinkToNearest()

        def DrainEnergy(self, amount):
            self.energyregenim -= amount
            if self.energyregenim <= -1.0:
                sub = int(-self.energyregenim)
                self.energyregenim += sub
                self.energy = max(0, self.energy - sub)
                if self.energy == 0:
                    self.energyregenim = 0.0

        def CanLink(self):
            return self.energy > 0 and gpGlobals.curtime >= self.overloadendtime

        def LinkToNearest(self):
            # Find nearest forcefield generator
            bestgen = None
            gen = gEntList.FindEntityByClassnameWithin(None, self.link_target, self.GetAbsOrigin(), self.maxgenrange)
            while gen:
                if gen == self:
                    gen = gEntList.FindEntityByClassnameWithin(gen, self.link_target, self.GetAbsOrigin(), self.maxgenrange)
                    continue
                dist = (self.GetAbsOrigin() - gen.GetAbsOrigin()).Length2D()
                if not bestgen:
                    bestgen = gen
                    bestdist = dist
                else:
                    if dist < bestdist:
                        bestgen = gen
                        bestdist = dist
                gen = gEntList.FindEntityByClassnameWithin(gen, self.link_target, self.GetAbsOrigin(), self.maxgenrange)
                
            if bestgen and not self.GetLink(bestgen):
                if self.CanLink() and bestgen.CanLink():
                    self.CreateLink(bestgen)
                else:
                    delay = max(2.0, self.overloadendtime - gpGlobals.curtime, bestgen.overloadendtime - gpGlobals.curtime) + 0.1
                    self.AddDelayedLink(bestgen.GetHandle(), delay)
                
        def GetLink(self, othergen):
            for link in self.links:
                if link.gen1 == othergen or link.gen2 == othergen:
                    return link
            return None
            
        def CreateLink(self, othergen):
            if othergen == self:
                return
            if othergen.powered_1 and not othergen.powered:
                return
            if self.powered_1 and not self.powered:
                return
            if othergen.constructionstate != othergen.BS_CONSTRUCTED:
                return
            if self.constructionstate != self.BS_CONSTRUCTED:
                return
            if not self.CanLink() or not othergen.CanLink():
                return
            owner = self.GetOwnerNumber()        
            unitowner = othergen.GetOwnerNumber()
            owners = ListAlliesOfOwnerNumber(owner)
            unitowners = ListAlliesOfOwnerNumber(unitowner)
            if unitowners != owners:
                return
                
            dir = othergen.GetAbsOrigin() - self.GetAbsOrigin()
            dir.z = 0.0
            dist = VectorNormalize(dir)
            angle = QAngle()
            VectorAngles(dir, angle)
            
            mins = -Vector((dist/2.0)-16.0, 48.0, -self.WorldAlignMins().z)
            maxs = Vector((dist/2.0)-16.0, 48.0, self.WorldAlignMaxs().z-32.0)
            
            origin = self.GetAbsOrigin() + dir * (dist/2.0)
            origin.z = self.GetAbsOrigin().z + self.WorldAlignMins().z + (maxs.z - mins.z)/2.0

            # Create the pusher
            link = CreateEntityByName('comb_shield')
            link.SetAbsOrigin(origin)
            link.SetOwnerNumber(self.GetOwnerNumber())
            DispatchSpawn(link)
            link.Activate()
            UTIL_SetSize(link, mins, maxs)
            link.SetAbsAngles(angle)
            
            link.AddFOWFlags(self.GetFOWFlags())
            link.gen1 = self.GetHandle()
            link.gen2 = othergen.GetHandle()
            link.Enable()
            
            self.LinkToShield(link)

            othergen.LinkToShield(link)
            
        def LinkToShield(self, shield):
            self.links.append(shield)
            
        def DestroyLink(self, link):
            UTIL_Remove(link)
            
        def DestroyAllLinks(self):
            self.delayedlinks = []
            self.SetThink(None, 0, 'DelayedLinkThink')
            links = self.links[:]
            for link in links:
                self.DestroyLink(link)
        
        def AddDelayedLink(self, othergen, delay):
            self.delayedlinks = [dl for dl in self.delayedlinks if dl[0] != othergen]
            self.delayedlinks.append( (othergen, gpGlobals.curtime + delay ) )
            self.SetThink(self.DelayedLinkThink, gpGlobals.curtime + 0.1, 'DelayedLinkThink')
        
        def DelayedLinkThink(self):
            if not self.delayedlinks:
                return
            delayedlinks = list(self.delayedlinks)
            for dl in delayedlinks:
                if dl[1] < gpGlobals.curtime:
                    self.delayedlinks.remove(dl)
                    if dl[0] and not self.GetLink(dl[0]):
                        self.CreateLink(dl[0])
                    
            if self.delayedlinks:
                self.SetThink(self.DelayedLinkThink, gpGlobals.curtime + 0.1, 'DelayedLinkThink')

    maxgenrange = FloatField(value=1024.0)
    overloadendtime = 0.0
    link_target = 'build_comb_shieldgen'
    powered_1 = False

@entity('build_comb_shieldgen_powered', networked=True )
class CombineShieldGeneratorPowered(BasePoweredBuilding, CombineShieldGenerator):
    def Spawn(self):
        super().Spawn()

        self.SetUseCustomCanBeSeenCheck(True)
    if isserver:
        def UpdateEnergy(self, interval):
            if not self.powered:
                return
            super().UpdateEnergy(interval)

        def OnPoweredChanged(self):
            BasePoweredBuilding.OnPoweredChanged(self)
            if not self.powered:
                self.DestroyAllLinks()
                self.SetUseCustomCanBeSeenCheck(False)
            else:
                self.LinkToNearest()
                self.SetUseCustomCanBeSeenCheck(True)
    
        def CustomCanBeSeen(self, unit=None):
            if unit: 
                if relationships[(self.GetOwnerNumber(), unit.GetOwnerNumber())] != D_LI:
                    return False
            return True
            
    autoconstruct = False
    buildtarget = Vector(0, -210, 0)
    buildangle = QAngle(0, 0, 0)
    rallylineenabled = False
    link_target = 'build_comb_shieldgen_powered'
    powered_1 = True

class OverrunCombineShieldGenInfo(WarsBuildingInfo):
    name = 'overrun_build_comb_shieldgen'
    displayname = '#BuildCombShieldGen_Name'
    description = '#BuildCombShieldGen_Description'
    cls_name = 'build_comb_shieldgen' #they dont need power in overeun
    image_name = 'vgui/combine/buildings/build_comb_shield.vmt'
    image_dis_name = 'vgui/combine/buildings/build_comb_shield.vmt'
    modelname = 'models/props_combine/combine_generator01.mdl'
    health = 500
    unitenergy = 100
    buildtime = 25.0
    attributes = ['building', 'stun']
    placemaxrange = 96.0
    placeatmins = True
    viewdistance = 896
    costs = [('kills', 50)]
    techrequirements = ['or_tier3_research']
    abilities = {
        0 : 'genconnect',
        1 : 'gendestroylinks',
        8 : 'cancel',
    }
    sound_death = 'build_comb_mturret_explode'
    sai_hint = WarsBuildingInfo.sai_hint | set(['sai_building_shieldgen'])

class CombineShieldGenInfo(PoweredBuildingInfo):
    name = 'build_comb_shieldgen'
    cls_name = 'build_comb_shieldgen_powered'
    displayname = '#BuildCombShieldGen_Name'
    description = '#BuildCombShieldGen_Description'
    image_name = 'vgui/combine/buildings/build_comb_shield.vmt'
    image_dis_name = 'vgui/combine/buildings/build_comb_shield.vmt'
    modelname = 'models/props_combine/combine_generator01.mdl'
    health = 500
    unitenergy = 100
    buildtime = 20.0
    placeatmins = True
    viewdistance = 640
    attributes = ['building', 'stun']
    costs = [('requisition', 20), ('power', 5)]
    techrequirements = ['build_comb_armory']
    abilities = {
        0 : 'genconnect_powered',
        1 : 'gendestroylinks',
        8 : 'cancel',
    }
    sound_death = 'build_comb_mturret_explode'
    sai_hint = PoweredBuildingInfo.sai_hint | set(['sai_building_shieldgen'])

class AbilityDefenseCombineUnlock(AbilityUpgrade):
    name = 'combine_defense_buildings_unlock'
    displayname = '#DefenseCombineUnlock_Name'
    description = '#DefenseCombineUnlock_Description'
    image_name = "vgui/abilities/unlock_defense.vmt"
    buildtime = 60.0
    costs = [('requisition', 50), ('power', 50)]