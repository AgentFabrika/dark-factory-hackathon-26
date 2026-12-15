"""Kendi stratejin için başlangıç. Her senaryoda bir kez yeni bir Deney oluşturulur."""
from planning import plan_day


class Deney:
    def plan(self, snapshot):
        # snapshot["day"], snapshot["slots"], snapshot["open_exposures"],
        # snapshot["deployments"], snapshot["advisories"], snapshot["releases"]
        # Varsayılan davranış bizim planlayıcıyla aynı. İlk fikrini burada dene.
        return plan_day(snapshot)

    def feedback(self, reward, done):
        # Günün planından sonra gelir. reward = -günlük kayıp.
        # done son gün True olur. Varsayılan olarak hiçbir şey öğrenilmez.
        pass
