// Session ownership shared by the wx terminal bridge.
(() => {
  "use strict";
  let generation = null;

  function set(next) {
    if (!Number.isSafeInteger(next) || next < 0
        || (generation !== null && next < generation)) return;
    generation = next;
  }

  function matches(candidate) {
    return Number.isSafeInteger(candidate) && candidate === generation;
  }

  function postInput(post, data, extra = {}) {
    post({ type: "input", data, ...extra, sessionGeneration: generation });
  }

  function postResize(post, dimensions) {
    post({ type: "resize", ...dimensions, sessionGeneration: generation });
  }

  window.hpcSession = Object.freeze({ set, matches, postInput, postResize });
  window.hpcSetSessionGeneration = set;
})();
