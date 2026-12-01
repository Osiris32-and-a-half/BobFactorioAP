{% from "macros.lua" import dict_to_lua, variable_to_lua %}
-- this file gets written automatically by the Archipelago Randomizer and is in its raw form a Jinja2 Templates

local function add_normal_custom_recipe(name, categories, energy, ingredients, products, productivity)
    if data.raw["recipe"][name] then
        local recipe = data.raw["recipe"][name]
        recipe.categories = categories
        recipe.energy_required = energy
        recipe.ingredients = ingredients
        recipe.results = products
        if productivity then
            recipe.allow_productivity = productivity
        end
    else
        if productivity == nil then
            productivity = true -- enable productivity if new recipe and unspecified
        end
        data.raw["recipe"][name] = {
            type = "recipe",
            name = name,
            categories = categories,
            energy_required = energy,
            ingredients = ingredients,
            results = products,
            allow_productivity = productivity
        }
    end
end


{%- for recipe_name, recipe in custom_recipes.items() %}
add_normal_custom_recipe(
{# todo add check for non-standard recipe categories #}
    {{ lua_string(recipe_name) }},
    {{variable_to_lua(recipe.categories)}},
    {{recipe.energy}},
    {{recipe.ingredients_export}},
    {{recipe.products_export}},
    {{variable_to_lua(recipe.productivity)}}
)
{%- endfor %}