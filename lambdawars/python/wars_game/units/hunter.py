from srcbase import *
from vmath import Vector, QAngle, VectorNormalize, RandomVector, VectorAngles
import random
from entities import entity, Activity
from core.units import UnitInfo, UnitBaseCombatHuman as BaseClass, EventHandlerAnimation
from core.abilities import AbilityUpgrade, AbilityJumpGroup
from core.ents.homingprojectile import HomingProjectile
from unit_helper import UnitAnimConfig, LegAnimType_t
from particles import PrecacheParticleSystem, DispatchParticleEffect, PATTACH_ABSORIGIN_FOLLOW, PATTACH_POINT_FOLLOW
from wars_game.statuseffects import StunnedEffectInfo
from wars_game.buildings.neutral_barricade import NeutralBarricadeInfo

if isserver:
    from entities import (PropBreakablePrecacheAll, CTakeDamageInfo, RadiusDamage, CLASS_NONE,
                          CreateEntityByName, D_HT, ImpulseScale, SpawnBlood)
    from utils import UTIL_PrecacheOther, UTIL_SetOrigin
    from gameinterface import ConVar, PrecacheMaterial
    from unit_helper import BaseAnimEventHandler, EmitSoundAnimEventHandler
    from core.ents.precache import precache_once

if isserver:
    hunter_cheap_explosions = ConVar("hunter_cheap_explosions", "1")
    s_nFlechetteFuseAttach = -1

    def ApplyChargeDamage(hunter, pTarget, flDamage):
        """ Purpose: Calculate & apply damage & force for a charge to a target.
            Done outside of the hunter because we need to do this inside a trace filter. """
        attackDir = ( pTarget.WorldSpaceCenter() - hunter.WorldSpaceCenter() )
        VectorNormalize( attackDir )
        offset = RandomVector( -32, 32 ) + pTarget.WorldSpaceCenter()

        # Generate enough force to make a 75kg guy move away at 700 in/sec
        # FIXME: Make it more proper, it deals too much damage.
        vecForce = attackDir * ImpulseScale( 75, 700 )

        # Deal the damage
        info = CTakeDamageInfo( hunter, hunter, vecForce, offset, flDamage, DMG_CLUB )
        pTarget.TakeDamage( info )

    @entity('hunter_flechette')
    class HunterFlechette(HomingProjectile):
        @staticmethod
        def FlechetteCreate(vecOrigin, angAngles, owner, enemy, damage=4.0, velocity=320):
            # Create a new entity with CHunterFlechette private data
            flechette = CreateEntityByName("hunter_flechette")
            UTIL_SetOrigin(flechette, vecOrigin)
            flechette.SetAbsAngles(angAngles)
            flechette.damage = damage
            flechette.velocity = velocity
            flechette.dietime = gpGlobals.curtime + 2.0
            flechette.explodetolerance = 32.0
            flechette.SetOwnerEntity(owner)
            flechette.SetOwnerNumber(owner.GetOwnerNumber())
            flechette.Spawn()
            flechette.Activate()
            flechette.SetTargetAndFire(enemy)
            return flechette

        def CreateSprites(self):
            DispatchParticleEffect("hunter_flechette_trail", PATTACH_ABSORIGIN_FOLLOW, self)
            return True

        @precache_once
        def Precache(self):
            super().Precache()

            self.PrecacheScriptSound("NPC_Hunter.FlechetteExplode")

            PrecacheParticleSystem("hunter_flechette_trail")
            PrecacheParticleSystem("hunter_particle_splash")

        def Spawn(self):
            super().Spawn()

            # Make us glow until we've hit the wall
            self.skin = 1

        def SetTargetAndFire(self, *args, **kwargs):
            super().SetTargetAndFire(*args, **kwargs)

            self.CreateSprites()

        def Activate(self):
            super().Activate()
            self.SetupGlobalModelData()

        def SetupGlobalModelData(self):
            global s_nFlechetteFuseAttach
            if s_nFlechetteFuseAttach == -1:
                s_nFlechetteFuseAttach = self.LookupAttachment("attach_fuse")

        s_nExplosionCount = 0

        def ProjectileThink(self):
            self.UpdateLastKnowOrigin()
            origin = self.GetAbsOrigin()
            dir = self.lastorigin - origin
            dist = VectorNormalize(dir)

            traveldist = self.velocity * self.thinkfreq
            if dist < traveldist:
                traveldist = dist
            self.SetAbsOrigin(origin + (dir * traveldist))

            angles = QAngle()
            VectorAngles(dir, Vector(0, 0, 1), angles)
            self.SetAbsAngles(angles)

            if self.died:
                return

            if (self.GetAbsOrigin() - self.lastorigin).Length() < 1.0:
                self.OnReachEndDestination()
                self.ProjectileImpact(self.projtarget)
                return

            if self.dietime and self.dietime < gpGlobals.curtime:
                self.OnReachEndDestination()
                self.ProjectileDie()
                return

            self.SetNextThink(gpGlobals.curtime + self.thinkfreq)

        def Explode(self):
            self.SetSolid( SOLID_NONE )

            # Don't catch self in own explosion!
            self.takedamage = DAMAGE_NO

            self.EmitSound( "NPC_Hunter.FlechetteExplode" )

            # Move the explosion effect to the tip to reduce intersection with the world.
            vecFuse = Vector()
            self.GetAttachment( s_nFlechetteFuseAttach, vecFuse )
            DispatchParticleEffect("hunter_particle_splash", vecFuse, self.GetAbsAngles(), None)

            nDamageType = DMG_DISSOLVE

            owner = self.GetOwnerEntity()

            explodedamage = self.damage

            # Perf optimization - only every other explosion makes a physics force. self is
            # hardly noticeable since flechettes usually explode in clumps.
            self.s_nExplosionCount += 1
            if (self.s_nExplosionCount & 0x01) and hunter_cheap_explosions.GetBool():
                nDamageType |= DMG_PREVENT_PHYSICS_FORCE

            if self.projtarget:
                origin = self.GetAbsOrigin()
                dmginfo = CTakeDamageInfo(self, owner, explodedamage, DMG_DISSOLVE | DMG_NEVERGIB)
                dmginfo.attributes = owner.attributes if owner else None
                dmginfo.SetDamagePosition(origin)
                RadiusDamage(dmginfo, self.GetAbsOrigin(), self.exploderadius, CLASS_NONE, None)
            else:
                dmginfo = CTakeDamageInfo(self, owner, explodedamage, nDamageType)
                dmginfo.attributes = owner.attributes if owner else None
                RadiusDamage(dmginfo, self.GetAbsOrigin(), self.exploderadius, CLASS_NONE, None)

            self.AddEffects(EF_NODRAW)

            self.SetThink(self.SUB_Remove)
            self.SetNextThink(gpGlobals.curtime + 0.1)

        modelname = "models/weapons/hunter_flechette.mdl"
        damage = 4.0
        exploderadius = 64.0

@entity('unit_hunter', networked=True)
class UnitHunter(BaseClass):
    if isserver:
        def Precache(self):
            super().Precache()

            PropBreakablePrecacheAll("models/hunter.mdl")

            self.PrecacheScriptSound( "NPC_Hunter.Idle" )
            self.PrecacheScriptSound( "NPC_Hunter.Scan" )
            self.PrecacheScriptSound( "NPC_Hunter.Alert" )
            self.PrecacheScriptSound( "NPC_Hunter.Pain" )
            self.PrecacheScriptSound( "NPC_Hunter.PreCharge" )
            self.PrecacheScriptSound( "NPC_Hunter.Angry" )
            self.PrecacheScriptSound( "NPC_Hunter.Death" )
            self.PrecacheScriptSound( "NPC_Hunter.FireMinigun" )
            self.PrecacheScriptSound( "NPC_Hunter.Footstep" )
            self.PrecacheScriptSound( "NPC_Hunter.BackFootstep" )
            self.PrecacheScriptSound( "NPC_Hunter.FlechetteVolleyWarn" )
            self.PrecacheScriptSound( "NPC_Hunter.FlechetteShoot" )
            self.PrecacheScriptSound( "NPC_Hunter.FlechetteShootLoop" )
            self.PrecacheScriptSound( "NPC_Hunter.FlankAnnounce" )
            self.PrecacheScriptSound( "NPC_Hunter.MeleeAnnounce" )
            self.PrecacheScriptSound( "NPC_Hunter.MeleeHit" )
            self.PrecacheScriptSound( "NPC_Hunter.TackleAnnounce" )
            self.PrecacheScriptSound( "NPC_Hunter.TackleHit" )
            self.PrecacheScriptSound( "NPC_Hunter.ChargeHitEnemy" )
            self.PrecacheScriptSound( "NPC_Hunter.ChargeHitWorld" )
            self.PrecacheScriptSound( "NPC_Hunter.FoundEnemy" )
            self.PrecacheScriptSound( "NPC_Hunter.FoundEnemyAck" )
            self.PrecacheScriptSound( "NPC_Hunter.DefendStrider" )
            self.PrecacheScriptSound( "NPC_Hunter.HitByVehicle" )

            PrecacheParticleSystem( "hunter_muzzle_flash" )
            PrecacheParticleSystem( "blood_impact_synth_01" )
            PrecacheParticleSystem( "blood_impact_synth_01_arc_parent" )
            PrecacheParticleSystem( "blood_spurt_synth_01" )
            PrecacheParticleSystem( "blood_drip_synth_01" )

            PrecacheMaterial( "effects/water_highlight" )

            UTIL_PrecacheOther( "hunter_flechette" )

    def Spawn(self):
        super().Spawn()

        self.SetBloodColor(DONT_BLEED)

    if isclient:
        bleedingfx = None

        def OnDataChanged(self, type):
            super().OnDataChanged(type)

            # Start bleeding at 30% health.
            if (self.health <= self.maxhealth * 0.3):
                self.StartBleeding()
            else:
                self.StopBleeding()

        def StartBleeding(self):
            if self.isbleeding:
                return
            self.isbleeding = True

            prop = self.ParticleProp()

            # Start gushing blood from our... anus or something.
            if not self.bleedingfx:
                self.bleedingfx = prop.Create("blood_drip_synth_01", PATTACH_POINT_FOLLOW, self.animstate.headbottomattachment)

            # Emit spurts of our blood
            self.SetNextClientThink(gpGlobals.curtime + 0.1)

        def StopBleeding(self):
            if not self.isbleeding:
                return

            prop = self.ParticleProp()
            if self.bleedingfx:
                prop.StopEmission(self.bleedingfx)
                self.bleedingfx = None

            self.isbleeding = False

        def ClientThink(self):
            """ Our health is low. Show damage effects. """
            if not self.isbleeding:
                return

            # Spurt blood from random points on the hunter's head.
            vecOrigin = Vector()
            angDir = QAngle()
            self.GetAttachment(self.animstate.headcenterattachment, vecOrigin, angDir)

            vecDir = RandomVector( -1, 1 )
            VectorNormalize( vecDir )
            VectorAngles( vecDir, Vector( 0, 0, 1 ), angDir )

            vecDir *= self.animstate.headradius
            DispatchParticleEffect( "blood_spurt_synth_01", vecOrigin + vecDir, angDir )

            self.SetNextClientThink(gpGlobals.curtime + random.uniform(0.6, 1.5))

    def DoMuzzleFlash(self, nAttachment):
        super().DoMuzzleFlash()

        DispatchParticleEffect("hunter_muzzle_flash", PATTACH_POINT_FOLLOW, self, nAttachment)

    def GetShootDir(self, vecSrc, pTargetEntity):
        """ Given a target to shoot at, decide where to aim. """
        self.EmitSound("NPC_Hunter.FlechetteShoot")
        vecDir = pTargetEntity.BodyTarget(vecSrc) - vecSrc
        VectorNormalize(vecDir)
        return vecDir

    def ShootFlechette(self, pTargetEntity):
        if not pTargetEntity:
            return False

        # Choose the next muzzle to shoot from.
        vecSrc = Vector()
        angMuzzle = QAngle()

        if self.topmuzzle:
            self.GetAttachment(self.animstate.topgunattachment, vecSrc, angMuzzle)
            self.DoMuzzleFlash(self.animstate.topgunattachment)
        else:
            self.GetAttachment(self.animstate.bottomgunattachment, vecSrc, angMuzzle)
            self.DoMuzzleFlash(self.animstate.bottomgunattachment)

        self.topmuzzle = not self.topmuzzle

        vecShoot = self.GetShootDir(vecSrc, pTargetEntity)

        angShoot = QAngle()
        VectorAngles(vecShoot, angShoot)

        attackinfo = self.unitinfo.AttackRange
        flechette = HunterFlechette.FlechetteCreate(vecSrc, angShoot, self, pTargetEntity, damage=attackinfo.damage, velocity=self.flechettespeed)

        flechette.AddEffects(EF_NOSHADOW)

        return False

    def ChargeDamage(self, target):
        if not target:
            return

        flDamage = 600

        # Calculate the physics force
        ApplyChargeDamage(self, target, flDamage)

        # Stun target if still alive
        if target and target.IsUnit() and target.IsAlive():
            StunnedEffectInfo.CreateAndApply(target, attacker=self, duration=3)

    def HandleChargeImpact(self, vecImpact, hitentity):
        """ Handles the guard charging into something. Returns 0 on no impact, 1 on world and 2 on entity. """
        # Cause a shock wave from this point which will disrupt nearby physics objects
        self.ImpactShock(vecImpact, 128, 350)

        # Did we hit anything interesting?
        if not hitentity or hitentity.IsWorld():
            # Did we manage to find him? If not, increment our charge miss count and abort.
            if hitentity.IsWorld():
                self.chargemisses += 1
                return 1

        # Hit anything we don't like
        hitisbarricade = hitentity.IsUnit() and issubclass(getattr(hitentity, 'unitinfo', None), NeutralBarricadeInfo)
        if self.IRelationType(hitentity) == D_HT or hitisbarricade:
            if hitentity not in self.chargehitunits:
                self.EmitSound( "NPC_Hunter.ChargeHitEnemy" )

                self.ChargeDamage( hitentity )

                hitentity.ApplyAbsVelocityImpulse( ( self.BodyDirection2D() * 400 ) + Vector( 0, 0, 200 ) )

                if not hitentity.IsAlive():
                    self.enemy = None

                # We've hit something, so clear our miss count
                self.chargemisses = 0

                self.chargehitunits.add(hitentity)

            isbuilding = hitentity.IsUnit() and getattr(hitentity, 'isbuilding', False)
            if not isbuilding:
                return 0 # Keep running, don't crash

        # Hit something we don't hate. If it's not moveable, crash into it.
        if hitentity.GetMoveType() == MOVETYPE_NONE or hitentity.GetMoveType() == MOVETYPE_PUSH:
            return 1

        # If it's a vphysics object that's too heavy, crash into it too.
        if hitentity.GetMoveType() == MOVETYPE_VPHYSICS:
            pPhysics = hitentity.VPhysicsGetObject()
            if pPhysics:
                if not pPhysics.IsMoveable() or pPhysics.GetMass() > self.VPhysicsGetObject().GetMass() * 0.5:
                    return 1

        return 0

    if isserver:
        __firetimeout = 0.25

        def StartRangeAttack(self, enemy):
            if (gpGlobals.curtime - self.nextattacktime) > self.__firetimeout:
                self.nextattacktime = gpGlobals.curtime - 0.001

            while self.nextattacktime < gpGlobals.curtime:
                attackinfo = self.unitinfo.AttackRange
                self.ShootFlechette(enemy)
                self.currentburst -= 1
                if self.currentburst <= 0:
                    self.nextattacktime = gpGlobals.curtime + random.uniform(attackinfo.minresttime, attackinfo.maxresttime) - 0.001
                    self.currentburst = random.randint(attackinfo.minburst, attackinfo.maxburst)
                else:
                    self.nextattacktime += attackinfo.attackspeed
                self.DoAnimation(self.ANIM_RANGE_ATTACK1)
            return False
        wasincombat = None
        _next_combat_check = 0.0

        def UnitThink(self):
            super().UnitThink()

            if gpGlobals.curtime >= self._next_combat_check:
                self._next_combat_check = gpGlobals.curtime + 0.5
                isincombat = self.IsInCombat()
                attackinfo = self.unitinfo.AttackRange
                if isincombat != self.wasincombat:
                    self.wasincombat = isincombat
                    if not isincombat and self.currentburst < attackinfo.minburst:
                        self.currentburst = random.randint(attackinfo.minburst, attackinfo.maxburst)

        def IsInCombat(self):
            """ Tests if this unit is considered as being in combat. """
            attackinfo = self.unitinfo.AttackRange
            outofcombattime = random.uniform(attackinfo.minresttime, attackinfo.maxresttime)

            # Should have taken damage any time soon
            if self.enemy or gpGlobals.curtime - self.lasttakedamage < outofcombattime:
                return True

            return False
    else:
        def StartRangeAttack(self, enemy):
            self.DoAnimation(self.ANIM_RANGE_ATTACK1)
            return False

    if isserver:
        def StartMeleeAttack(self, enemy):
            # Do melee damage
            self.MeleeAttack(self.unitinfo.AttackMelee.maxrange, self.unitinfo.AttackMelee.damage, QAngle(20.0, 0.0, -12.0), Vector(-250.0, 1.0, 1.0))

            return super().StartMeleeAttack(enemy)

    def MeleeAttack(self, distance, damage, viewpunch, shove):
        enthurt = self.CheckTraceHullAttack( distance, -Vector(16,16,32), Vector(16,16,32), damage, self.unitinfo.AttackMelee.damagetype, 5.0 )
        if enthurt != None:     # hitted something
            # Play a random attack hit sound
            self.EmitSound( "NPC_Hunter.MeleeHit" )
            self.EmitSound( "NPC_Hunter.TackleHit" )
            SpawnBlood(enthurt.GetAbsOrigin(), Vector(0,0,1), enthurt.BloodColor(), damage)

    animconfig = UnitAnimConfig(
        maxbodyyawdegrees=60.0,
        leganimtype=LegAnimType_t.LEGANIM_8WAY,
        useaimsequences=False,
    )

    class AnimStateClass(BaseClass.AnimStateClass):
        def OnNewModel(self):
            super().OnNewModel()

            outer = self.outer

            self.bodyyaw = outer.LookupPoseParameter("body_yaw")
            self.bodypitch = outer.LookupPoseParameter("body_pitch")

            self.aimyaw = outer.LookupPoseParameter("aim_yaw")
            self.aimpitch = outer.LookupPoseParameter("aim_pitch")

            self.topgunattachment = outer.LookupAttachment( "top_eye" )
            self.bottomgunattachment = outer.LookupAttachment( "bottom_eye" )
            self.staggeryawposeparam = outer.LookupAttachment( "stagger_yaw" )

            self.headcenterattachment = outer.LookupAttachment( "head_center" )
            self.headbottomattachment = outer.LookupAttachment( "head_radius_measure" )

            # Measure the radius of the head.
            vecHeadCenter = Vector()
            vecHeadBottom = Vector()
            outer.GetAttachment( self.headcenterattachment, vecHeadCenter )
            outer.GetAttachment( self.headbottomattachment, vecHeadBottom )
            self.headradius = ( vecHeadCenter - vecHeadBottom ).Length()

            self.SetOuterPoseParameter(self.aimpitch, 0)
            self.SetOuterPoseParameter(self.aimyaw, 0)

        def OnEndSpecificActivity(self, specificactivity):
            if specificactivity == self.outer.ACT_HUNTER_CHARGE_START or specificactivity == self.outer.ACT_HUNTER_CHARGE_RUN:
                return self.outer.ACT_HUNTER_CHARGE_RUN
            return super().OnEndSpecificActivity(specificactivity)

        topgunattachment = -1
        bottomgunattachment = -1
        staggeryawposeparam = -1

    # Ability sounds
    abilitysounds = {
        'attackmove' : 'ability_comb_hunter_attackmove',
        'holdposition' : 'ability_comb_hunter_holdposition',
    }

    # Activity list
    activitylist = list(BaseClass.activitylist)
    activitylist.extend( [
        'ACT_HUNTER_DEPLOYRA2',
        'ACT_HUNTER_DODGER',
        'ACT_HUNTER_DODGEL',
        'ACT_HUNTER_GESTURE_SHOOT',
        'ACT_HUNTER_FLINCH_STICKYBOMB',
        'ACT_HUNTER_STAGGER',
        'ACT_DI_HUNTER_MELEE',
        'ACT_DI_HUNTER_THROW',
        'ACT_HUNTER_MELEE_ATTACK1_VS_PLAYER',
        'ACT_HUNTER_ANGRY',
        'ACT_HUNTER_WALK_ANGRY',
        'ACT_HUNTER_FOUND_ENEMY',
        'ACT_HUNTER_FOUND_ENEMY_ACK',
        'ACT_HUNTER_CHARGE_START',
        'ACT_HUNTER_CHARGE_RUN',
        'ACT_HUNTER_CHARGE_STOP',
        'ACT_HUNTER_CHARGE_CRASH',
        'ACT_HUNTER_CHARGE_HIT',
        'ACT_HUNTER_RANGE_ATTACK2_UNPLANTED',
        'ACT_HUNTER_IDLE_PLANTED',
        'ACT_HUNTER_FLINCH_N',
        'ACT_HUNTER_FLINCH_S',
        'ACT_HUNTER_FLINCH_E',
        'ACT_HUNTER_FLINCH_W',
    ] )

    # Activity translation table
    acttables = dict(BaseClass.acttables)
    acttables.update({
        'default' : {
            Activity.ACT_MP_JUMP_FLOAT : Activity.ACT_GLIDE,
        }
    })

    # Events
    events = dict(BaseClass.events)
    events.update({
        'ANIM_STARTCHARGE' : EventHandlerAnimation('ACT_HUNTER_CHARGE_START'),
        'ANIM_STOPCHARGE' : EventHandlerAnimation('ACT_HUNTER_CHARGE_STOP'),
        'ANIM_CRASHCHARGE' : EventHandlerAnimation('ACT_HUNTER_CHARGE_CRASH'),
        'AE_BEING_JUMP' : EventHandlerAnimation(Activity.ACT_JUMP),
    })

    if isserver:
        # Anim events
        aetable = {
            'AE_HUNTER_FOOTSTEP_LEFT' : EmitSoundAnimEventHandler('NPC_Hunter.Footstep'),
            'AE_HUNTER_FOOTSTEP_RIGHT' : EmitSoundAnimEventHandler('NPC_Hunter.Footstep'),
            'AE_HUNTER_FOOTSTEP_BACK' : EmitSoundAnimEventHandler('NPC_Hunter.BackFootstep'),
            'AE_HUNTER_MELEE_ANNOUNCE' : EmitSoundAnimEventHandler('NPC_Hunter.MeleeAnnounce'),

            'AE_HUNTER_MELEE_ATTACK_LEFT' : BaseAnimEventHandler(),
            'AE_HUNTER_MELEE_ATTACK_RIGHT' : BaseAnimEventHandler(),
            'AE_HUNTER_DIE' : None,
            'AE_HUNTER_SPRAY_BLOOD' : None,
            'AE_HUNTER_START_EXPRESSION' : BaseAnimEventHandler(),
            'AE_HUNTER_END_EXPRESSION' : BaseAnimEventHandler(),
        }

    attackmelee1act = 'ACT_HUNTER_MELEE_ATTACK1_VS_PLAYER'
    attackrange1act = Activity.ACT_RANGE_ATTACK2

    topmuzzle = False
    currentburst = 10
    canshootmove = False
    chargemisses = 0
    isbleeding = False

    flechettespeed = 2000

    barsoffsetz = 32.0

    customeyeoffset = Vector(-7.424252, -1.865250, 68.108299)

class CombineHunterUnlock(AbilityUpgrade):
    name = 'combine_hunter_unlock'
    displayname = '#CombHunterUnlock_Name'
    description = '#CombHunterUnlock_Description'
    image_name = "vgui/abilities/ability_unknown.vmt"
    buildtime = 200.0
    costs = [[('kills', 5)], [('requisition', 5)]]

class AbilityHunterJump(AbilityJumpGroup):
    name = 'hunter_jump'
    hidden = True
    jumpgravity = 0.5
    jump_start_anim_speed = 5.0
    maxrange = 768
    jump_homing = True
    only_direct = False
    only_navmesh = True
    jumpstartsound = 'NPC_Hunter.PreCharge'
    image_name = 'vgui/combine/abilities/combine_hunter_jump'
    displayname = '#AbilityHunterJump_Name'
    description = '#AbilityHunterJump_Description'
    rechargetime = 6.0
    sai_hint = AbilityJumpGroup.sai_hint | set(['sai_combine_ball'])

class CombineHunterInfo(UnitInfo):
    name = 'unit_hunter'
    cls_name = 'unit_hunter'
    displayname = '#CombHunter_Name'
    description = '#CombHunter_Description'
    image_name = 'vgui/combine/units/unit_hunter'
    costs = [('requisition', 75), ('power', 60)]
    buildtime = 45.0
    health = 500
    maxspeed = 380.0
    population = 3
    viewdistance = 896
    attributes = ['synth', 'flechette']
    modelname = 'models/hunter.mdl'
    hulltype = 'HULL_MEDIUM_TALL'
    sound_select = 'unit_hunter_select'
    sound_move = 'unit_hunter_move'
    sound_attack = 'unit_hunter_attack'
    sound_death = 'NPC_Hunter.Death'
    abilities = {
        0 : 'chargehunter',
        1: 'hunter_jump',
        8 : 'attackmove',
        9 : 'holdposition',
        10 : 'patrol',
    }

    class AttackMelee(UnitInfo.AttackMelee):
        damage = 100
        damagetype = DMG_SLASH
        attackspeed = 1.5

    class AttackRange(UnitInfo.AttackRange):
        damage = 16
        cone = 0.99
        minrange = 64.0
        maxrange = 512.0
        attackspeed = 0.1
        usesbursts = True
        minburst = 10
        maxburst = 10
        minresttime = 1.0
        maxresttime = 1.0
    attacks = ['AttackMelee', 'AttackRange']
    infest_zombietype = None # Prevent zombiefying headcrab_infest ability

class OverrunCombineHunterInfo(CombineHunterInfo):
    name = 'overrun_unit_hunter'
    hidden = True
    buildtime = 0
    techrequirements = ['or_tier3_research']
    tier = 0
    costs = [('kills', 15)]