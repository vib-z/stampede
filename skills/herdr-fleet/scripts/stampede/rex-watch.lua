-- rex-watch.lua: one stampede job's Rex session, heard instead of asked (docs/REX.md).
--
-- herdr-event-rex runs one per open Rex job, always naming that job's session:
--   rex --autostart=false do -s <the job's session> rex-watch.lua
-- with STAMPEDE_REX_HANDLER set to fleet-job, STAMPEDE_REX_SESSION to the session and STAMPEDE_REX_LISTENER to its
-- token. It hands each event to
-- `fleet-job _rex-event` as JSON on stdin: attach once its handlers are in place; every change of a status record at
-- once (status: the inbox lines need each one), naming its record, and the records one callback removed (removed, one
-- event for all of them), since fleet-job makes a pane's state from all its records; a notice once a done, blocked or idle held for DEBOUNCE seconds (what a
-- bot hears, so a flicker counts once); and a program's exit or a pane's close at once, after any notice still held
-- back. fleet-job acts only on a pane stampede opened in an open job's session. It never types into a pane. It ends
-- when its session closes.
--
-- Adapted from lua/bot-watch.lua of rex-grokbot-bridge (https://github.com/smarzban/rex-grokbot-bridge, commit
-- 235105480c6501e17cb2c59e24846863b767bc14): state kept per block and status record, the change filter, the debounce,
-- and the clean-up when a record is removed or a pane closes.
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
local NOTICE = { done = true, blocked = true, idle = true }  -- the states a bot can hear of
local SESSION = os.getenv("STAMPEDE_REX_SESSION") or ""
local LISTENER = os.getenv("STAMPEDE_REX_LISTENER") or ""  -- herdr-event-rex's token for this watch

local function hand(event)  -- what fleet-job said, also printed to the watcher's log
  local ok, r = pcall(rex.exec, { HANDLER, "_rex-event" }, { stdin = rex.json.encode(event), timeout = 60 })
  local said = ok and r and ((r.stdout or "") .. (r.stderr or "")):gsub("%s+$", "") or tostring(r)
  if said ~= "" then
    print(os.date("!%Y-%m-%dT%H:%M:%SZ") .. " " .. event.event .. " " .. event.block .. ": " .. said)
  end
  return said
end

local states = {}   -- "block|record id" -> the last state that status record reported
local pending = {}  -- "block|record id" -> {timer, event}: a notice held back for DEBOUNCE seconds

local function cancel(key)  -- a notice no longer wanted: never sent
  if pending[key] then
    pending[key].timer:cancel()
    pending[key] = nil
  end
end

local function flush(block)  -- a pane's notices still held back go now, before its exit or its close
  local prefix = block .. "|"
  for key, held in pairs(pending) do
    if key:sub(1, #prefix) == prefix then
      held.timer:cancel()
      pending[key] = nil
      hand(held.event)
    end
  end
end

rex.on("terminal.program_status_changed", function(ctx, ev)
  local record = ev.record or {}
  local block, state = ctx.block_id, record.state
  if not block or not state then return end
  local key = block .. "|" .. (ev.id or "")
  if states[key] == state then return end  -- a message or progress update: the same state
  states[key] = state
  cancel(key)
  local function event(name)
    return { event = name, session = ctx.session_id, block = block, record = ev.id or "", state = state,
             kind = record.kind, app = record.effective_app or record.app, at = os.time() }
  end
  hand(event("status"))
  if NOTICE[state] then
    local notice = event("notice")
    pending[key] = { event = notice, timer = rex.after(DEBOUNCE, function()
      pending[key] = nil
      if states[key] == state then hand(notice) end
    end) }
  end
end)

rex.on("terminal.program_status_removed", function(ctx, ev)
  local block = ctx.block_id
  if not block then return end
  local ids = ev.ids or { ev.id or "" }
  for _, id in ipairs(ids) do
    cancel(block .. "|" .. id)  -- before any flush: a removed record's notice is never sent
    states[block .. "|" .. id] = nil
  end
  -- one event for the callback: fleet-job removes them as one change, never one at a time through a state they never had
  hand({ event = "removed", session = ctx.session_id, block = block, records = ids, at = os.time() })
end)

rex.on("terminal.child_exited", function(ctx, ev)
  local block = ctx.block_id
  if not block then return end
  flush(block)
  hand({ event = "exited", session = ctx.session_id, block = block, exit_code = ev.exit_code, at = os.time() })
end)

rex.on("block_closed", function(ctx, ev)
  local block = ev.block_id
  if not block then return end
  flush(block)
  local prefix = block .. "|"
  for key in pairs(states) do
    if key:sub(1, #prefix) == prefix then states[key] = nil end
  end
  hand({ event = "closed", session = ctx.session_id, block = block, at = os.time() })
end)

print("rex-watch: listening, debounce " .. DEBOUNCE .. "s")
-- each pane's state now: what came before is read once; with every pane read, fleet-job acknowledges LISTENER. Unless
-- it answered ATTACH ok or ATTACH stale (a pane it could not read, a handler that timed out or said nothing), it attaches
-- again after 5, 10, 20, 40, then every 60 seconds, until it can.
local tries = 0
local function attach()
  local said = hand({ event = "attach", session = SESSION, block = "", listener = LISTENER, at = os.time() })
  if not (said:find("ATTACH ok", 1, true) or said:find("ATTACH stale", 1, true)) then
    tries = tries + 1
    rex.after(math.min(60, 5 * 2 ^ (tries - 1)), attach)
  end
end
attach()
