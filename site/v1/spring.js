/**
 * A damped spring, solved exactly: one step of 100 ms ends where ten steps of 10 ms end.
 *   response  seconds for one full swing if nothing slowed it down
 *   damping   1 arrives without passing the goal, .8 passes it by 1.5%, .5 by 16%
 *   rest      closer than this counts as arrived, in the unit of the value
 */
export class Spring {
  constructor(value = 0, { response = 0.4, damping = 1, rest = 0.02 } = {}) {
    Object.assign(this, { value, goal: value, speed: 0, response, damping, rest });
  }
  /** Heads for a new goal. Keeps its speed unless it gets another one. */
  aim(goal, speed = this.speed) {
    this.goal = goal;
    this.speed = speed;
  }
  /** Is there at once. */
  jump(value) {
    this.value = this.goal = value;
    this.speed = 0;
  }
  get resting() {
    return Math.abs(this.goal - this.value) < this.rest && Math.abs(this.speed) < this.rest * 20;
  }
  step(dt) {
    const pace = (2 * Math.PI) / this.response;
    const drag = Math.min(1, this.damping) * pace;
    const swing = Math.sqrt(pace * pace - drag * drag);
    const c = Math.cos(swing * dt);
    const s = swing ? Math.sin(swing * dt) / swing : dt;
    const fade = Math.exp(-drag * dt);
    const [x, v] = [this.value - this.goal, this.speed];
    this.value = this.goal + fade * ((c + drag * s) * x + s * v);
    this.speed = fade * ((c - drag * s) * v - pace * pace * s * x);
    if (this.resting) this.jump(this.goal);
    return this.value;
  }
}

/** A small pull counts in full, a long one flattens out towards the limit. */
export const softLimit = (pull, limit) => limit * Math.tanh(pull / limit);
