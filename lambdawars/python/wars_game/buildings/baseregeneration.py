from vmath import Vector
from entities import entity
from core.buildings import UnitBaseBuilding as BaseClass

if isserver:
    from entities import D_LI, CreateEntityByName, DispatchSpawn
    from core.ents import CTriggerArea
    from particles import PrecacheParticleSystem
    from utils import UTIL_SetSize, UTIL_SetOrigin, UTIL_Remove
else:
    from particles import PATTACH_ABSORIGIN_FOLLOW

BUNKER_NAMES = frozenset((
    'build_comb_bunker',
    'overrun_build_comb_bunker',
    'build_reb_bunker',
    'overrun_build_reb_bunker',
))

if isserver:
    @entity('trigger_heal_area')
    class HealArea(CTriggerArea):
        def Spawn(self):
            self.Precache()

            super().Spawn()

            self.SetThink(self.HealThink, gpGlobals.curtime, 'HealThink')

        def Heal(self, unit, heal):
            """
            @type unit: core.units.base.UnitBase
            @type heal: float
            """
            # Must not be mechanic
            if 'mechanic' in unit.attributes:
                return

            if unit.health < unit.maxhealth:
                self.healing = True
                unit.health += min(heal, (unit.maxhealth - unit.health))
                if hasattr(unit, 'EFFECT_DOHEAL'):
                    unit.DoAnimation(unit.EFFECT_DOHEAL)

        def HealThink(self):
            dt = gpGlobals.curtime - self.GetLastThink('HealThink')
            heal = int(round(dt * self.healrate))

            self.healing = False

            for entity in self.touchingents:
                if not entity or not entity.IsUnit() or entity.IRelationType(self) != D_LI:
                    continue

                if entity.isbuilding:
                    # Heal friendly units inside bunkers
                    if entity.unitinfo.name in BUNKER_NAMES:
                        for unit in entity.units:
                            self.Heal(unit, heal)
                    continue

                self.Heal(entity, heal)

            self.SetNextThink(gpGlobals.curtime + 0.5, 'HealThink')

        #: Heal rate per second of this building
        healrate = 4
        #: Whether or not the area was healing units last think
        healing = False


@entity('build_baseregeneration', networked=True)
class BaseRegeneration(BaseClass):
    if isserver:
        def Precache(self):
            super().Precache()

            PrecacheParticleSystem(self.rangerangeparticlename)

        def Spawn(self):
            super().Spawn()

            zmin = self.WorldAlignMins().z
            zmax = self.WorldAlignMaxs().z
            origin = self.GetAbsOrigin()
            origin.z += zmin

            self.healarea = CreateEntityByName('trigger_heal_area')
            self.healarea.startdisabled = self.healarea_startdisabled
            self.healarea.SetOwnerNumber(self.GetOwnerNumber())
            UTIL_SetOrigin(self.healarea, origin)
            UTIL_SetSize(self.healarea, -Vector(self.healradius, self.healradius, -zmin), Vector(self.healradius, self.healradius, zmax))
            DispatchSpawn(self.healarea)
            self.healarea.SetOwnerEntity(self)
            self.healarea.SetParent(self)
            self.healarea.Activate()
            if self.healarea_startdisabled:
                self.UpdateHealAreaState()

        def Event_Killed(self, info):
            super().Event_Killed(info)

            if self.healarea:
                UTIL_Remove(self.healarea)
                self.healarea = None

        def UpdateOnRemove(self):
            super().UpdateOnRemove()

            if self.healarea:
                UTIL_Remove(self.healarea)
                self.healarea = None

        def SetConstructionState(self, state):
            super().SetConstructionState(state)

            if self.healarea_startdisabled:
                self.UpdateHealAreaState()

        def UpdateHealAreaState(self):
            if self.healarea:
                if self.constructionstate == self.BS_CONSTRUCTED:
                    self.healarea.Enable()
                else:
                    self.healarea.Disable()

        def OnChangeOwnerNumber(self, oldownernumber):
            super().OnChangeOwnerNumber(oldownernumber)

            if self.healarea:
                self.healarea.SetOwnerNumber(self.GetOwnerNumber())

    if isclient:
        def UpdateOnRemove(self):
            super().UpdateOnRemove()

            self.DisableRangeRadiusOverlay()

        def ExplodeHandler(self, event):
            self.DisableRangeRadiusOverlay()
            super().ExplodeHandler(event)

        def EnableRangeRadiusOverlay(self):
            if self.rangerangeoverlay:
                return
            mins = self.CollisionProp().OBBMins()
            self.rangerangeoverlay = self.ParticleProp().Create(self.rangerangeparticlename, PATTACH_ABSORIGIN_FOLLOW, -1, Vector(0, 0, mins.z))
            if self.rangerangeoverlay:
                self.rangerangeoverlay.SetControlPoint(4, self.GetTeamColor(True))
                self.rangerangeoverlay.SetControlPoint(2, Vector(self.healradius, 0, 0))

        def OnTeamColorChanged(self):
            super().OnTeamColorChanged()

            if self.rangerangeoverlay:
                self.rangerangeoverlay.SetControlPoint(4, self.GetTeamColor(True))

        def DisableRangeRadiusOverlay(self):
            if not self.rangerangeoverlay:
                return
            self.ParticleProp().StopEmission(self.rangerangeoverlay, False, False, True)
            self.rangerangeoverlay = None

        def OnSelected(self, player):
            super().OnSelected(player)

            self.EnableRangeRadiusOverlay()

        def OnDeSelected(self, player):
            super().OnDeSelected(player)

            self.DisableRangeRadiusOverlay()

    healarea = None
    healarea_startdisabled = True
    autoconstruct = False
    healradius = 256
    rangerangeparticlename = 'range_radius_health'
    rangerangeoverlay = None


@entity('passive_regeneration', networked=True)
class PassiveRegeneration(BaseRegeneration):
    healarea_startdisabled = False
