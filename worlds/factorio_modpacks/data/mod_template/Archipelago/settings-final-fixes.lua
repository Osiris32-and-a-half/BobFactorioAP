{% from "macros.lua" import variable_to_lua %}
{%- for mod, settings in mod_settings.items() %}
{%- for setting_name, info in settings.items() %}
data.raw[{{ lua_string(info['type']) }}][{{ lua_string(setting_name) }}].hidden = true
{%- if info['type'] == "bool-setting" or info['type'] == "color-setting" %}
data.raw[{{ lua_string(info['type']) }}][{{ lua_string(setting_name) }}].forced_value = {{ variable_to_lua(info['value']) }}
data.raw[{{ lua_string(info['type']) }}][{{ lua_string(setting_name) }}].default_value = {{ variable_to_lua(info['value']) }}
{%- else %}
{%- if info['type'] == "string-setting" %}
data.raw[{{ lua_string(info['type']) }}][{{ lua_string(setting_name) }}].allowed_values = { {{ lua_string(info['value']) }} }
data.raw[{{ lua_string(info['type']) }}][{{ lua_string(setting_name) }}].default_value = {{ lua_string(info['value']) }}
{%- else %}
data.raw[{{ lua_string(info['type']) }}][{{ lua_string(setting_name) }}].allowed_values = { {{ variable_to_lua(info['value']) }} }
data.raw[{{ lua_string(info['type']) }}][{{ lua_string(setting_name) }}].default_value = {{ variable_to_lua(info['value']) }}
{% endif -%}
{% endif -%}
{% endfor -%}
{% endfor -%}