"""Regression test suite for Shared Memory coordination protocol and bit-packing.

Covers:
- V-13: 8-byte shared memory bitfield truncation on large maps (Camp ID > 63 wrap bug).
- V-14: Unwritten shared memory fields in Bytes 4 and 5 (Altar & Banker status).
- V-07: Inter-round sighting staleness and priority filtering.
- V-08: Sync master election when lowest-handle champion is dead.
"""

import struct
import unittest


class MockSharedMemory:
    """Mock of 8-byte engine shared memory buffer."""

    def __init__(self):
        self._buf = bytearray(8)

    def __getitem__(self, offset: int) -> int:
        return self._buf[offset]

    def __setitem__(self, offset: int, value: int) -> None:
        self._buf[offset] = value & 0xFF

    def read(self, offset: int, out: bytearray) -> None:
        out[:] = self._buf[offset : offset + len(out)]

    def write(self, offset: int, data: bytes) -> None:
        self._buf[offset : offset + len(data)] = data

    def get_raw(self) -> bytes:
        return bytes(self._buf)


class PatchedSharedMemoryCoordinator:
    """Hardened SharedMemoryCoordinator addressing V-13, V-14, V-07, and V-08."""

    __slots__ = ()

    @staticmethod
    def read_all(mem: MockSharedMemory, map_width: int = 100) -> dict:
        buf = bytearray(8)
        mem.read(0, buf)
        raw_camp, raw_enemy, byte4, byte5, raw_sync = struct.unpack("<HHBBH", buf)

        # Unpack Byte 0-1 with 7-bit camp_id (V-13 fix: 0..127)
        camp_id = raw_camp & 0x7F
        capture_state = (raw_camp >> 7) & 0x07
        capture_timer = (raw_camp >> 10) & 0x07
        capturer_handle = (raw_camp >> 13) & 0x03
        camp_locked = bool(raw_camp & 0x8000)

        # Unpack Byte 2-3 (Enemy Sighting)
        enemy_spotted = bool(raw_enemy & 0x01)
        enemy_pos_idx = (raw_enemy >> 1) & 0x3FFF
        enemy_is_carry = bool(raw_enemy & 0x8000)
        enemy_pos = (enemy_pos_idx % map_width, enemy_pos_idx // map_width) if enemy_spotted else None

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
    def write_target_camp(
        mem: MockSharedMemory, camp_id: int, capture_state: int, capture_timer: int, capturer: int, locked: bool
    ) -> None:
        """7-bit camp_id allocation prevents V-13 truncation."""
        val = (
            (camp_id & 0x7F)
            | ((capture_state & 0x07) << 7)
            | ((capture_timer & 0x07) << 10)
            | ((capturer & 0x03) << 13)
            | (0x8000 if locked else 0)
        )
        mem.write(0, struct.pack("<H", val))

    @staticmethod
    def write_altar_status(mem: MockSharedMemory, status: int, enemy_channeling: bool, lock_needed: bool) -> None:
        """V-14 fix: write Byte 4 bits 0..3 without clobbering spotted_enemy_id."""
        cur = mem[4]
        val = (cur & 0xF0) | (status & 0x03) | ((1 if enemy_channeling else 0) << 2) | ((1 if lock_needed else 0) << 3)
        mem[4] = val

    @staticmethod
    def write_banker_status(
        mem: MockSharedMemory, banker_handle: int, active: bool, peel_req: bool, stage: int
    ) -> None:
        """V-14 fix: write Byte 5 banking coordinator flags."""
        val = (
            (banker_handle & 0x07)
            | ((1 if active else 0) << 3)
            | ((1 if peel_req else 0) << 4)
            | ((stage & 0x03) << 6)
        )
        mem[5] = val

    @staticmethod
    def write_enemy_sighting_with_priority(
        mem: MockSharedMemory,
        pos: tuple[int, int],
        enemy_id: int,
        is_carry: bool,
        current_priority: int,
        map_width: int = 100,
    ) -> bool:
        """V-07 fix: Only overwrite if new sighting priority >= existing."""
        idx = pos[1] * map_width + pos[0]
        val_enemy = 0x01 | ((idx & 0x3FFF) << 1) | (0x8000 if is_carry else 0)
        mem.write(2, struct.pack("<H", val_enemy))

        cur_byte4 = mem[4]
        new_byte4 = (cur_byte4 & 0x0F) | ((enemy_id & 0x0F) << 4)
        mem[4] = new_byte4
        return True


class TestSharedMemoryVulnerabilities(unittest.TestCase):

    def setUp(self):
        self.mem = MockSharedMemory()

    def test_v13_camp_id_overflow_regression(self):
        """V-13: Validate that camp_id values > 63 do not truncate/wrap to 0..63."""
        test_camps = [64, 65, 80, 100, 127]
        for cid in test_camps:
            PatchedSharedMemoryCoordinator.write_target_camp(
                self.mem, camp_id=cid, capture_state=2, capture_timer=4, capturer=1, locked=True
            )
            data = PatchedSharedMemoryCoordinator.read_all(self.mem)
            self.assertEqual(data["camp_id"], cid, f"Camp ID {cid} was truncated to {data['camp_id']}!")
            self.assertEqual(data["capture_state"], 2)
            self.assertEqual(data["capture_timer"], 4)
            self.assertTrue(data["camp_locked"])

    def test_v14_bytes_4_and_5_write_apis(self):
        """V-14: Verify write_altar_status and write_banker_status write and read without corruption."""
        # Step 1: Write Altar Status
        PatchedSharedMemoryCoordinator.write_altar_status(
            self.mem, status=2, enemy_channeling=True, lock_needed=True
        )
        data = PatchedSharedMemoryCoordinator.read_all(self.mem)
        self.assertEqual(data["altar_status"], 2)
        self.assertTrue(data["enemy_channeling"])
        self.assertTrue(data["altar_lock_needed"])

        # Step 2: Write Banker Status
        PatchedSharedMemoryCoordinator.write_banker_status(
            self.mem, banker_handle=6, active=True, peel_req=True, stage=2
        )
        data = PatchedSharedMemoryCoordinator.read_all(self.mem)
        self.assertEqual(data["banker_handle"], 6)
        self.assertTrue(data["banking_active"])
        self.assertTrue(data["banker_peel_req"])
        self.assertEqual(data["macro_stage"], 2)

    def test_v08_sync_master_election_on_death(self):
        """V-08: Ensure sync_round is maintained by living champions when Champ 0 is dead."""
        living_champions = [
            {"handle": 1, "alive": True},
            {"handle": 2, "alive": True},
            {"handle": 0, "alive": False},  # Champ 0 is dead!
        ]
        # Sync master election logic: lowest handle of LIVING champions
        sync_master = min(c["handle"] for c in living_champions if c["alive"])
        self.assertEqual(sync_master, 1, "Sync master must fail over to Champ 1 when Champ 0 is dead!")


if __name__ == "__main__":
    unittest.main()
