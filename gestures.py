"""Turn stable hand poses and mirrored horizontal motion into discrete commands."""
from collections import deque


class GestureGate:
    # Coordinates are normalized to the camera frame (0 to 1).
    SWIPE_DISTANCE = 0.10
    SWIPE_WINDOW = 1.0
    SWIPE_MIN_TIME = 0.06
    SWIPE_MAX_VERTICAL = 0.18
    POINTING_GRACE = 0.25
    COOLDOWN = 0.65
    PALM_HOLD = 0.65
    PALM_DRIFT = 0.15
    PALM_GRACE = 0.20
    POSE_HOLD = 0.5

    COMMANDS = {
        'Thumb_Up': 'confirm',
        'Victory': 'ingredients',
        'Closed_Fist': 'undo',
        'Open_Palm': 'toggle',
    }

    def __init__(self):
        self.pose = None
        self.since = 0
        self.latched = False
        self.last = -10
        self.points = deque()
        self.last_pointing = None
        self.palm_anchor = None
        self.last_palm = None

    def update(self, pose, x, y, now):
        """Convert a pose and normalized hand position into at most one debounced command."""
        visible = x is not None and y is not None
        if not visible:
            pose = None
        elif pose in ('None', 'Unknown'):
            pose = None

        # A brief low-confidence frame need not cancel a pointing swipe.
        # Never bridge a missing hand or a different recognized pose.
        if pose == 'Pointing_Up':
            if (self.last_pointing is not None
                    and now - self.last_pointing > self.POINTING_GRACE):
                self.points.clear()
            self.last_pointing = now
        elif (pose is None and visible and self.pose == 'Pointing_Up'
              and self.last_pointing is not None
              and now - self.last_pointing <= self.POINTING_GRACE):
            pose = 'Pointing_Up'
        else:
            self.last_pointing = None

        # Preserve an open-palm hold across brief uncertain frames, but
        # only issue a toggle on a frame that actually confirms the palm.
        palm_confirmed = pose == 'Open_Palm'
        if palm_confirmed:
            self.last_palm = now
        elif (pose is None and visible and self.pose == 'Open_Palm'
              and self.last_palm is not None
              and now - self.last_palm <= self.PALM_GRACE):
            pose = 'Open_Palm'
        else:
            self.last_palm = None

        if pose != self.pose:
            self.pose = pose
            self.since = now
            self.latched = False
            self.points.clear()
            self.palm_anchor = None

        if pose == 'Pointing_Up' and visible:
            self.points.append((now, x, y))
            while self.points and now - self.points[0][0] > self.SWIPE_WINDOW:
                self.points.popleft()

            if not self.latched and now - self.last >= self.COOLDOWN:
                # Compare with recent positions instead of only the first.
                # Horizontal motion must dominate vertical motion.
                for t, x0, y0 in self.points:
                    dx, dy = x - x0, y - y0
                    if (now - t >= self.SWIPE_MIN_TIME
                            and abs(dx) >= self.SWIPE_DISTANCE
                            and abs(dy) <= self.SWIPE_MAX_VERTICAL
                            and abs(dx) >= 1.2 * abs(dy)):
                        self.latched = True
                        self.last = now
                        return 'next' if dx > 0 else 'previous'
            return None

        # Open palm is now reserved for activation/deactivation only.
        if pose == 'Open_Palm' and visible:
            if self.palm_anchor is None:
                self.palm_anchor = (x, y)
            ax, ay = self.palm_anchor
            if abs(x - ax) > self.PALM_DRIFT or abs(y - ay) > self.PALM_DRIFT:
                self.palm_anchor = (x, y)
                self.since = now

        hold = self.PALM_HOLD if pose == 'Open_Palm' else self.POSE_HOLD
        if (pose in self.COMMANDS and not self.latched
                and (pose != 'Open_Palm' or palm_confirmed)
                and now - self.since >= hold
                and now - self.last >= self.COOLDOWN):
            self.latched = True
            self.last = now
            return self.COMMANDS[pose]

        return None
