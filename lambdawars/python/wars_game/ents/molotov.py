from srcbase import SOLID_BBOX, FSOLID_NOT_STANDABLE, COLLISION_GROUP_DEBRIS, DMG_BURN
from vmath import Vector
from entities import entity
from core.ents import ThrowableObject as BaseClass
from core.units import CreateUnit
from utils import UTIL_EntitiesInSphere
from particles import PrecacheParticleSystem, PATTACH_ABSORIGIN_FOLLOW
from wars_game.abilities.throwmolotov import MolotovAttack
from fields import BooleanField

if isserver:
    from entities import CTakeDamageInfo, D_LI

@entity('molotov', networked=True)
class Molotov(BaseClass):
    if isserver:
        def Precache(self):
            self.PrecacheModel(self.MOLOTOV_MODEL)
            self.PrecacheScriptSound('molotov.ignite')
            self.PrecacheScriptSound('molotov.extinguish')

            PrecacheParticleSystem(self.molotov_particle_name)

            super().Precache()

        def Spawn(self):
            self.Precache()

            super().Spawn()

            self.SetModel(self.MOLOTOV_MODEL)
            self.SetSolidFlags(FSOLID_NOT_STANDABLE)
            self.SetCollisionGroup(COLLISION_GROUP_DEBRIS)
            self.CreateVPhysics()
            
            thrower = self.GetThrower()
            if thrower:
                self.spawnpos = thrower.GetAbsOrigin()
                self.SetAbsOrigin(self.spawnpos)
            else:
                self.spawnpos = self.GetAbsOrigin()

            self.Ignite(12.0, False)
            flame_entity = self.GetEffectEntity() # Above Ignite call sets the effect entity to the flame entity
            flame_entity.SetOwnerNumber(self.GetOwnerNumber())
            flame_entity.SetAttacker(self)
            flame_entity.SetFlameRadiusDamagePerSecond(0) # Pure visual

    def CreateVPhysics(self):
        # Create the object in the physics system
        self.VPhysicsInitNormal(SOLID_BBOX, 0, False)
        self.VPhysicsGetObject().EnableDrag(False)
        return True

    def Detonate(self):
        self.SetTouch(None)
        self.Extinguish()
        self.is_burning_on_ground = True
        if gpGlobals.curtime - self.__last_molotov_ignite_sound > 1.5:
            self.EmitSound('molotov.ignite')
            Molotov.__last_molotov_ignite_sound = gpGlobals.curtime
        self.burn_start_thinktime = gpGlobals.curtime
        self.SetThink(self.MolotovBurnThink, gpGlobals.curtime)
        
    def VPhysicsCollision(self, index, event):
        super().VPhysicsCollision(index, event)

        min_fly_time = 0.15
        max_fly_dist = 32.0

        dist = 0.0
        if hasattr(self, 'spawnpos'):
            try:
                dist = (self.GetAbsOrigin() - self.spawnpos).Length()
            except:
                dist = 0.0

        if gpGlobals.curtime - self.spawntime < min_fly_time and dist <= max_fly_dist:
            return

        self.Extinguish()

        targets = UTIL_EntitiesInSphere(320, self.GetAbsOrigin(), 16.0, 0)
        for target in targets:
            if target and target != self and target.GetClassname() == self.GetClassname() and target.is_burning_on_ground:
                # Increase burn time
                target.burn_start_thinktime = gpGlobals.curtime
                # Remove our self
                self.SetThink(self.SUB_Remove, gpGlobals.curtime)
                return

        physobj = self.VPhysicsGetObject()
        if physobj:
            vel = Vector()
            ang = Vector()
            physobj.GetVelocity(vel, ang)
            vel.x = vel.y = 0.0
            physobj.SetVelocity(vel, ang)

        self.Detonate()

    def MolotovBurnThink(self):
        if self.burn_start_thinktime + self.burn_time < gpGlobals.curtime:
            self.is_burning_on_ground = False
            if gpGlobals.curtime - self.__last_molotov_extinguish_sound > 1.0:
                self.EmitSound('molotov.extinguish')
                Molotov.__last_molotov_extinguish_sound = gpGlobals.curtime
            self.SetThink(self.SUB_Remove, gpGlobals.curtime)
            return

        srcdamage = self.GetAbsOrigin()
        attacker = self.GetThrower()
        if not attacker and not self.damagecontroller:
            self.damagecontroller = CreateUnit('unit_damage_controller', owner_number=self.GetOwnerNumber())
        attacker = attacker or self.damagecontroller

        # TODO: in a better way!?
        attributes = {}
        for attr in MolotovAttack.attributes:
            attributes[attr.name] = attr(attacker)

        targets = UTIL_EntitiesInSphere(320, self.GetAbsOrigin(), 64.0, 0)
        for target in targets:
            if not target or not target.IsUnit():
                continue
            if target.IRelationType(attacker) == D_LI:
                continue
            if gpGlobals.curtime - getattr(target, '_last_molotov_dmg_time', -1.0) < 0.095:
                continue
            target._last_molotov_dmg_time = gpGlobals.curtime

            dmg_info = CTakeDamageInfo(self, attacker, 0, DMG_BURN)
            dmg_info.SetDamagePosition(srcdamage)
            dmg_info.attributes = attributes

            target.TakeDamage(dmg_info)

        self.SetNextThink(gpGlobals.curtime + 0.1)

    if isclient:
        def UpdateOnRemove(self):
            super().UpdateOnRemove()

            self.DestroyBurnParticle()

        def OnIsBurningOnGround(self):
            self.CreateBurnParticle()

        def DestroyBurnParticle(self):
            if not self.molotov_particle:
                return
            self.ParticleProp().StopEmission(self.molotov_particle)
            self.molotov_particle = None

        def CreateBurnParticle(self):
            if self.molotov_particle:
                return
            self.molotov_particle = self.ParticleProp().Create(self.molotov_particle_name, PATTACH_ABSORIGIN_FOLLOW)
            self.molotov_particle.SetControlPoint(1, Vector(60, 0, 0))
    else:
        def UpdateOnRemove(self):
            if self.damagecontroller:
                self.damagecontroller.Remove()
                self.damagecontroller = None

            super().UpdateOnRemove()

    burn_start_thinktime = 0
    MOLOTOV_MODEL = "models/props_junk/garbage_glassbottle003a.mdl"

    __last_molotov_ignite_sound = 0
    __last_molotov_extinguish_sound = 0

    burn_time = 3.0
    molotov_particle = None
    molotov_particle_name = 'particle_molotov_BASE'
    damagecontroller = None
    is_burning_on_ground = BooleanField(value=False, networked=True, clientchangecallback='OnIsBurningOnGround')
