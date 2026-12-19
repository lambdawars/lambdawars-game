"""Radio clicks for team voice, so it is not mistaken for proximity voice.

Combine uses the clicks in sound/ui/voice. The copies under
npc/combine_soldier are the unit-selection sounds and stay there.
Rebels use the prison radio noise, with radio_random10 through 13
reserved for the end click. A click from one player blocks the next
click from that player for two seconds. Proximity voice never reaches
this module.
"""
import random

from srcbase import TEAM_SPECTATOR, TEAM_UNASSIGNED
from srcbuiltins import IsPerFrameMethodRegistered, RegisterPerFrameMethod
from core.dispatch import receiver
from core.signals import postlevelinit, postlevelshutdown
from entities import CBaseEntity
from gameinterface import CRecipientFilter, ConVarRef
from sound import CHAN_STATIC, EmitSound, SNDLVL_NONE

if isserver:
    from utils import UTIL_GetPlayers, UTIL_PlayerByIndex

# A gap this long means the team-voice packets have stopped.
SILENCE_SECONDS = 0.5
COOLDOWN_SECONDS = 2.0

COMBINE_ON = (
    'ui/voice/on1.wav',
    'ui/voice/on2.wav',
)
COMBINE_OFF = (
    'ui/voice/off1.wav',
    'ui/voice/off2.wav',
    'ui/voice/off3.wav',
)
# Every prison radio file except radio_random10-13.
REBEL_ON = (
    'ambient/levels/prison/radio_random14.wav',
    'ambient/levels/prison/radio_random2.wav',
    'ambient/levels/prison/radio_random3.wav',
    'ambient/levels/prison/radio_random4.wav',
    'ambient/levels/prison/radio_random5.wav',
    'ambient/levels/prison/radio_random7.wav',
    'ambient/levels/prison/radio_random8.wav',
    'ambient/levels/prison/radio_random9.wav',
)
REBEL_OFF = (
    'ambient/levels/prison/radio_random10.wav',
    'ambient/levels/prison/radio_random11.wav',
    'ambient/levels/prison/radio_random12.wav',
    'ambient/levels/prison/radio_random13.wav',
)

# entindex -> last packet time, whether a session is open, next allowed click
_sessions = {}
_alltalk = None


def _AllTalk():
    """Return the replicated all-talk cvar, created on first use."""
    global _alltalk
    if _alltalk is None:
        _alltalk = ConVarRef('sv_alltalk')
    return _alltalk


def _SoundsFor(player, starting):
    """Pick the click list for this player's faction.

    Args:
        player: Speaking player.
        starting (bool): True for the start click, false for the end click.

    Returns:
        tuple of sound paths, or None when this faction has no radio click.
    """
    faction = player.GetFaction()
    if faction in ('combine', 'overrun_combine'):
        return COMBINE_ON if starting else COMBINE_OFF
    if faction in ('rebels', 'overrun_rebels'):
        return REBEL_ON if starting else REBEL_OFF
    return None


def _HearsTeamVoice(listener, talker):
    """True when this listener hears the talker's team voice.

    Args:
        listener: Player who might hear the click.
        talker: Player who is speaking.
    """
    if not listener or not talker:
        return False
    if listener == talker:
        return True
    if listener.GetTeamNumber() in (TEAM_SPECTATOR, TEAM_UNASSIGNED):
        return False
    if _AllTalk().GetBool():
        return True
    if not talker.IsAlive():
        if not listener.IsAlive():
            return listener.InSameTeam(talker)
        return False
    return listener.InSameTeam(talker)


def _Play(player, wav):
    """Play one non-positional click to everyone who hears this team voice.

    Args:
        player: Speaking player. The sound is emitted from this entity.
        wav (str): Sound path under the sound folder.
    """
    recipients = CRecipientFilter()
    for listener in UTIL_GetPlayers():
        if _HearsTeamVoice(listener, player):
            recipients.AddRecipient(listener)
    params = EmitSound()
    params.channel = CHAN_STATIC
    params.soundname = wav
    params.volume = 1.0
    params.soundlevel = SNDLVL_NONE
    player.EmitSoundFilter(recipients, player.entindex(), params)


def _TryClick(player, starting):
    """Play a start or end click when this player's cooldown has elapsed.

    Args:
        player: Speaking player.
        starting (bool): True for the start click, false for the end click.

    Returns:
        bool: True when a click was played.
    """
    state = _sessions.get(player.entindex())
    now = gpGlobals.curtime
    if state and now < state['next_sfx']:
        return False
    choices = _SoundsFor(player, starting)
    if not choices:
        return False
    _Play(player, random.choice(choices))
    if state:
        state['next_sfx'] = now + COOLDOWN_SECONDS
    return True


def NoteVoicePacket(player):
    """Record one team-voice packet and play the start click on a new session.

    Args:
        player: Player the server just received voice data from.
    """
    if not isserver or not player:
        return
    now = gpGlobals.curtime
    entindex = player.entindex()
    state = _sessions.get(entindex)
    if state is None:
        state = {'last': now, 'open': False, 'next_sfx': 0.0}
        _sessions[entindex] = state
    state['last'] = now
    if not state['open']:
        state['open'] = True
        _TryClick(player, True)


def CheckVoiceRadio():
    """Close team-voice sessions that have gone quiet, and play the end click."""
    if not isserver:
        return
    now = gpGlobals.curtime
    for entindex, state in list(_sessions.items()):
        if not state['open']:
            continue
        if now - state['last'] < SILENCE_SECONDS:
            continue
        state['open'] = False
        player = UTIL_PlayerByIndex(entindex)
        if player:
            _TryClick(player, False)


def _PrecacheClicks():
    """Precache the combine and rebel radio clicks."""
    for wav in COMBINE_ON + COMBINE_OFF + REBEL_ON + REBEL_OFF:
        CBaseEntity.PrecacheSound(wav)


if isserver:
    @receiver(postlevelinit)
    def _PrecacheVoiceRadio(**kwargs):
        """Precache radio clicks when a level finishes loading."""
        _PrecacheClicks()

    @receiver(postlevelshutdown)
    def _ClearVoiceRadio(**kwargs):
        """Drop click state when the level shuts down."""
        _sessions.clear()

    if not IsPerFrameMethodRegistered(CheckVoiceRadio):
        RegisterPerFrameMethod(CheckVoiceRadio)
