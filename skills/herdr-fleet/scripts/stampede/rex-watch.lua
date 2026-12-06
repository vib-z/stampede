-- rex-watch.lua: one stampede job's Rex session, heard instead of asked (docs/REX.md).
--
-- herdr-event-rex runs one per open Rex job, always naming that job's session:
--   rex --autostart=false do -s <the job's session> rex-watch.lua
-- with STAMPEDE_REX_HANDLER set to fleet-job. It hands each event to `fleet-job _rex-event` as JSON on stdin:
-- a pane's status once it changed and held for DEBOUNCE seconds, and a program's exit or a pane's close at once
-- (a status still held back goes first). fleet-job acts only on a pane stampede opened in an open job's session.
-- It never types into a pane. It ends when its session closes.
--
-- Adapted from lua/bot-watch.lua of rex-grokbot-bridge (https://github.com/smarzban/rex-grokbot-bridge, commit
-- 235105480c6501e17cb2c59e24846863b767bc14): the change filter, the debounce and the clean-up on a closed pane.
--
-- MIT License
--
-- Copyright (c) 2026 Saeed Marzban
--
-- Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
-- documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
-- rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to
-- permit persons to whom the Software is furnished to do so, subject to the following conditions:
--
-- The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
-- Software.
--
-- THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
-- WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
-- COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
-- OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

local HANDLER = os.getenv("STAMPEDE_REX_HANDLER")
if not HANDLER or HANDLER == "" then
  error("STAMPEDE_REX_HANDLER is not set: herdr-event-rex starts this watcher", 0)
end
local DEBOUNCE = 3

local function hand(event)
  local ok, r = pcall(rex.exec, { HANDLER, "_rex-event" }, { stdin = rex.json.encode(event), timeout = 60 })
  local said = ok and r and ((r.stdout or "") .. (r.stderr or "")):gsub("%s+$", "") or tostring(r)
  if said ~= "" then
    print(os.date("!%Y-%m-%dT%H:%M:%SZ") .. " " .. event.event .. " " .. event.block .. ": " .. said)
  end
end

local last = {}     -- block -> the last state it reported
local pending = {}  -- block -> {timer, event} held back for DEBOUNCE seconds

local function release(block)  -- a held-back status goes now, before an exit or a close
  local held = pending[block]
  if held then
    held.timer:cancel()
    pending[block] = nil
    hand(held.event)
  end
end

rex.on("terminal.program_status_changed", function(ctx, ev)
  local record = ev.record or {}
  local block, state = ctx.block_id, record.state
  if not block or not state or last[block] == state then return end  -- the same state again: nothing changed
  last[block] = state
  if pending[block] then pending[block].timer:cancel() end
  local event = { event = "status", session = ctx.session_id, block = block, state = state, kind = record.kind,
                  app = record.effective_app or record.app, at = os.time() }
  pending[block] = { event = event, timer = rex.after(DEBOUNCE, function()
    pending[block] = nil
    if last[block] == state then hand(event) end
  end) }
end)

rex.on("terminal.program_status_removed", function(ctx, ev)
  if ctx.block_id then last[ctx.block_id] = nil end
end)

rex.on("terminal.child_exited", function(ctx, ev)
  local block = ctx.block_id
  if not block then return end
  release(block)
  hand({ event = "exited", session = ctx.session_id, block = block, exit_code = ev.exit_code, at = os.time() })
end)

rex.on("block_closed", function(ctx, ev)
  local block = ev.block_id
  if not block then return end
  release(block)
  last[block] = nil
  hand({ event = "closed", session = ctx.session_id, block = block, at = os.time() })
end)

print("rex-watch: listening, debounce " .. DEBOUNCE .. "s")
