"""Crash-safe persistence: atomic snapshot plus append-only write-ahead log.

Each committed request appends one complete JSON line to wal.log before its HTTP response
is sent, so a process that is killed without shutdown loses nothing it has answered with.
The snapshot (state.json) is rewritten atomically on reset/import and on WAL compaction;
WAL records carry sequence numbers so a crash between the snapshot rename and the WAL
truncation cannot replay an operation twice.
"""

import json
import os


class Store:
    COMPACT_BYTES = 256 * 1024 * 1024

    def __init__(self, data_dir):
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)
        self.state_path = os.path.join(self.data_dir, "state.json")
        self.wal_path = os.path.join(self.data_dir, "wal.log")
        self.seq = 0
        self.wal_fd = None
        self._open_wal()

    def _open_wal(self, truncate=False):
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
        if truncate:
            flags |= os.O_TRUNC
        self.wal_fd = os.open(self.wal_path, flags, 0o644)

    def load(self):
        """Return (state_dict_or_None, records).  Ignores a partial trailing WAL line."""
        state = None
        if os.path.exists(self.state_path):
            try:
                with open(self.state_path, "r", encoding="utf-8") as handle:
                    snap = json.load(handle)
                candidate = snap.get("state")
                seq = int(snap.get("seq", 0))
                if isinstance(candidate, dict):
                    state = candidate
                    self.seq = seq
            except Exception:
                state = None
                self.seq = 0
        records = []
        max_seq = self.seq
        if os.path.exists(self.wal_path):
            try:
                with open(self.wal_path, "r", encoding="utf-8") as handle:
                    for line in handle:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            rec = json.loads(line)
                        except Exception:
                            break
                        if not isinstance(rec, dict) or type(rec.get("seq")) is not int:
                            break
                        if rec["seq"] <= self.seq:
                            continue
                        records.append(rec)
                        if rec["seq"] > max_seq:
                            max_seq = rec["seq"]
            except Exception:
                pass
        self.seq = max_seq
        return state, records

    def append(self, record):
        self.seq += 1
        record["seq"] = self.seq
        data = (json.dumps(record, separators=(",", ":"), ensure_ascii=False)
                + "\n").encode("utf-8")
        view = memoryview(data)
        while view:
            written = os.write(self.wal_fd, view)
            view = view[written:]
        return self.seq

    def wal_size(self):
        try:
            return os.fstat(self.wal_fd).st_size
        except OSError:
            return 0

    def save_snapshot(self, state_dict, seq=None):
        """Atomically replace the snapshot and truncate the WAL."""
        if seq is None:
            seq = self.seq + 1
        self.seq = seq
        doc = {"seq": seq, "state": state_dict}
        data = json.dumps(doc, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        tmp = self.state_path + ".tmp"
        with open(tmp, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, self.state_path)
        try:
            dir_fd = os.open(self.data_dir, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass
        try:
            os.close(self.wal_fd)
        except OSError:
            pass
        self._open_wal(truncate=True)
        try:
            os.fsync(self.wal_fd)
        except OSError:
            pass
