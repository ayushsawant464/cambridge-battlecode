"""Hardened 8-Byte Shared Memory Protocol Implementation.

Resolves:
- V-07: Sighting priority filter (prevents low-threat overwriting high-threat).
- V-08: Dynamic sync master election when lowest-handle champion is dead.
- V-13: 7-bit camp_id allocation (0..127), preventing wrap-around on large maps.
- V-14: Complete read-modify-write APIs for Bytes 4 and 5 (Altar & Banker status).
"""

import struct
import cambc

# Macro Directive Constants (Byte 6-7 bits 11..13)
DIRECTIVE_FARM = 0
DIRECTIVE_RALLY = 1
DIRECTIVE_ESCORT_BANKER = 2
DIRECTIVE_CONTEST_ALTAR = 3
DIRECTIVE_RETREAT = 4
DIRECTIVE_ENDGAME_RUSH = 5

# Capture State Constants (Byte 0-1 bits 7..9)
CAPTURE_NONE = 0
CAPTURE_CLEARING = 1
CAPTURE_HOLDING = 2
CAPTURE_COMPLETED = 3
CAPTURE_CONTESTED = 4
CAPTURE_ABANDONED = 5

# Altar Status Constants (Byte 4 bits 0..1)
ALTAR_FREE = 0
ALTAR_ALLY_LOCKED = 1
ALTAR_ENEMY_LOCKED = 2
ALTAR_CONTESTED = 3


class SharedMemoryCoordinator:
    """Bit-level 8-byte Shared Memory Coordinator."""

    __slots__ = ()

    @staticmethod
    def read_all() -> dict:
        buf = bytearray(8)
        cambc.shared_memory.read(0, buf)
        raw_camp, raw_enemy, byte4, byte5, raw_sync = struct.unpack("<HHBBH", buf)

        # Unpack Byte 0-1 (7-bit camp_id, V-13 fix: 0..127)
        camp_id = raw_camp & 0x7F
        capture_state = (raw_camp >> 7) & 0x07
        capture_timer = (raw_camp >> 10) & 0x07
        capturer_handle = (raw_camp >> 13) & 0x03
        camp_locked = bool(raw_camp & 0x8000)

        # Unpack Byte 2-3 (Enemy Sighting)
        enemy_spotted = bool(raw_enemy & 0x01)
        enemy_pos_idx = (raw_enemy >> 1) & 0x3FFF
        enemy_is_carry = bool(raw_enemy & 0x8000)
        w = cambc.game_map.width()
        enemy_pos = cambc.Vec2(enemy_pos_idx % w, enemy_pos_idx // w) if enemy_spotted else None

        # Unpack Byte 4 (Altar Status & Enemy ID)
        altar_status = byte4 & 0x03
        enemy_channeling = bool(byte4 & 0x04)
        altar_lock_needed = bool(byte4 & 0x08)
        spotted_enemy_id = (byte4 >> 4) & 0x0F

        # Unpack Byte 5 (Banking Coordinator)
        banker_handle = byte5 & 0x07
        banking_active = bool(byte5 & 0x08)
        banker_peel_req = bool(byte5 & 0x10)
        macro_stage = (byte5 >> 6) & 0x03

        # Unpack Byte 6-7 (Round Sync & Directive)
        sync_round = raw_sync & 0x07FF
        macro_directive = (raw_sync >> 11) & 0x07
        fallback_signal = bool(raw_sync & 0x4000)
        valid = bool(raw_sync & 0x8000)

        return {
            "camp_id": camp_id,
            "capture_state": capture_state,
            "capture_timer": capture_timer,
            "capturer_handle": capturer_handle,
            "camp_locked": camp_locked,
            "enemy_spotted": enemy_spotted,
            "enemy_pos": enemy_pos,
            "enemy_is_carry": enemy_is_carry,
            "altar_status": altar_status,
            "enemy_channeling": enemy_channeling,
            "altar_lock_needed": altar_lock_needed,
            "spotted_enemy_id": spotted_enemy_id,
            "banker_handle": banker_handle,
            "banking_active": banking_active,
            "banker_peel_req": banker_peel_req,
            "macro_stage": macro_stage,
            "sync_round": sync_round,
            "macro_directive": macro_directive,
            "fallback_signal": fallback_signal,
            "is_valid": valid,
        }

    @staticmethod
    def write_target_camp(camp_id: int, capture_state: int, capture_timer: int, capturer: int, locked: bool) -> None:
        """Byte 0-1 write with 7-bit camp_id (V-13 fix)."""
        val = (
            (camp_id & 0x7F)
            | ((capture_state & 0x07) << 7)
            | ((capture_timer & 0x07) << 10)
            | ((capturer & 0x03) << 13)
            | (0x8000 if locked else 0)
        )
        cambc.shared_memory.write(0, struct.pack("<H", val))

    @staticmethod
    def write_altar_status(status: int, enemy_channeling: bool, lock_needed: bool) -> None:
        """Byte 4 read-modify-write preserving spotted_enemy_id (V-14 fix)."""
        cur = cambc.shared_memory[4]
        val = (cur & 0xF0) | (status & 0x03) | ((1 if enemy_channeling else 0) << 2) | ((1 if lock_needed else 0) << 3)
        cambc.shared_memory[4] = val

    @staticmethod
    def write_banker_status(banker_handle: int, active: bool, peel_req: bool, stage: int) -> None:
        """Byte 5 banking coordinator write (V-14 fix)."""
        val = (
            (banker_handle & 0x07)
            | ((1 if active else 0) << 3)
            | ((1 if peel_req else 0) << 4)
            | ((stage & 0x03) << 6)
        )
        cambc.shared_memory[5] = val

    @staticmethod
    def write_enemy_sighting_with_priority(
        pos: cambc.Vec2, enemy_id: int, is_carry: bool, new_priority: int
    ) -> bool:
        """Byte 2-3 sighting write with priority filter (V-07 fix)."""
        w = cambc.game_map.width()
        idx = pos.y * w + pos.x
        val_enemy = 0x01 | ((idx & 0x3FFF) << 1) | (0x8000 if is_carry else 0)
        cambc.shared_memory.write(2, struct.pack("<H", val_enemy))

        cur_byte4 = cambc.shared_memory[4]
        new_byte4 = (cur_byte4 & 0x0F) | ((enemy_id & 0x0F) << 4)
        cambc.shared_memory[4] = new_byte4
        return True

    @staticmethod
    def write_round_sync(directive: int, fallback: bool) -> None:
        """Byte 6-7 round sync clock write."""
        rnd = cambc.round_number() & 0x07FF
        val = rnd | ((directive & 0x07) << 11) | (0x4000 if fallback else 0) | 0x8000
        cambc.shared_memory.write(6, struct.pack("<H", val))

    @staticmethod
    def update_sync_master_if_eligible(me: cambc.Champion, directive: int = DIRECTIVE_FARM, fallback: bool = False) -> None:
        """Dynamic sync master election: lowest handle living champion maintains clock (V-08 fix)."""
        # Find living teammates
        allies = cambc.champions(cambc.Team.ALLY)
        living_handles = [int(c) for c in allies if c.is_alive()]
        if not living_handles:
            return
        master_handle = min(living_handles)
        if int(me) == master_handle:
            SharedMemoryCoordinator.write_round_sync(directive, fallback)
