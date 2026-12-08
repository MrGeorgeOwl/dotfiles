-- Physical keys, so focus moves the same way on every keyboard layout.
local focus_keys = { left = "KeyH", down = "KeyJ", up = "KeyK", right = "KeyL" }

for direction, key in pairs(focus_keys) do
  local action = "pane.focus." .. direction
  rex.unbind("alt+cmd+" .. direction)
  rex.bind("cmd+[" .. key .. "]", action)
end

rex.bind("cmd+g", "session.switch")

rex.unbind("cmd+/")
rex.bind("cmd+b", "client.sidebar.toggle")
