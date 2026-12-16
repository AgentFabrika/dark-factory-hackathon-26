"""Edit this policy to try a new strategy. Each scenario starts with a fresh instance."""
from planning import plan_day


class CustomPolicy:
    def plan(self, snapshot):
        # The snapshot includes day, slots, open_exposures, deployments,
        # advisories and releases. Start by matching the existing planner.
        return plan_day(snapshot)

    def feedback(self, reward, done):
        # Reward is the negative daily loss. The last day sets done to True.
        # The default policy does not learn from feedback.
        pass
