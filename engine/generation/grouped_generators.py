"""Phase 5: Grouped Data Interpretation (1 chart/table -> 3 MCQs) and Grouped Cloze Test (1 passage -> 5 MCQs)."""
from __future__ import annotations

import random
from typing import Any

from engine.generation.parametric_generators import _make_options


def gen_grouped_di_set(rng: random.Random, start_idx: int, chart_kind: str = "bar") -> dict[str, Any]:
    """Generate 1 shared dataset (bar/line/pie/table) + 3 related, verified MCQs."""
    categories = ["2021", "2022", "2023", "2024", "2025"]
    # Choose clean multiples of 20 so averages, ratios, and percentages stay crisp
    series_a = [rng.choice([120, 160, 180, 200, 240, 280, 320]) for _ in categories]
    series_b = [rng.choice([100, 140, 150, 200, 220, 250, 300]) for _ in categories]
    if sum(series_a) == sum(series_b):
        series_a[0] += 40

    group_id = f"v2_grp_di_{start_idx}_{rng.randint(1000,9999)}"
    shared_title = (
        "The following bar graph shows the production (in thousand units) of Company A and Company B from 2021 to 2025."
        if chart_kind == "bar" else
        "The following line graph shows the sales (in thousand units) of Company A and Company B from 2021 to 2025."
        if chart_kind == "line" else
        "The following table shows the output (in thousand units) of Company A and Company B from 2021 to 2025."
    )

    chart_spec = {
        "kind": f"di_{chart_kind}",
        "categories": categories,
        "series": [
            {"name": "Company A", "values": series_a},
            {"name": "Company B", "values": series_b},
        ],
    }
    table_json = {
        "headers": ["Year"] + categories,
        "rows": [["Company A"] + [str(v) for v in series_a], ["Company B"] + [str(v) for v in series_b]],
    }

    # Q1: Average of Company A over the 5 years
    sum_a = sum(series_a)
    avg_a = round(sum_a / 5, 2)
    q1_opts, q1_ans = _make_options(rng, f"{avg_a:g}", [f"{avg_a + 12:g}", f"{max(10, avg_a - 14):g}", f"{round(sum(series_b)/5, 2):g}"])

    # Q2: Ratio of Company A to Company B in 2023 (index 2)
    import math
    a3, b3 = series_a[2], series_b[2]
    g = math.gcd(a3, b3)
    ra, rb = a3 // g, b3 // g
    if ra == rb:
        a3 += 20
        g = math.gcd(a3, b3)
        ra, rb = a3 // g, b3 // g
        series_a[2] = a3
        sum_a = sum(series_a)
        avg_a = round(sum_a / 5, 2)
        q1_opts, q1_ans = _make_options(rng, f"{avg_a:g}", [f"{avg_a + 12:g}", f"{max(10, avg_a - 14):g}", f"{round(sum(series_b)/5, 2):g}"])
        table_json["rows"][0][3] = str(a3)

    ratio_str = f"{ra} : {rb}"
    q2_opts, q2_ans = _make_options(rng, ratio_str, [f"{rb} : {ra}", f"{ra + 1} : {rb}", f"{ra} : {rb + 1}"])

    # Q3: Total combined difference |sum_a - sum_b|
    sum_b = sum(series_b)
    diff_ab = abs(sum_a - sum_b)
    if diff_ab == 0:
        series_a[4] += 50
        sum_a += 50
        diff_ab = 50
        table_json["rows"][0][5] = str(series_a[4])
    q3_opts, q3_ans = _make_options(rng, str(diff_ab), [str(diff_ab + 30), str(max(10, diff_ab - 20)), str(diff_ab + 60)])

    base_meta = {
        "group_id": group_id,
        "group_type": "grouped_di",
        "section": "quantitative_aptitude",
        "subject": "Quantitative Aptitude",
        "topic": "Data Interpretation",
        "subtopic": f"Grouped {chart_kind.title()} DI",
        "source_id": "synthetic_parametric_engine",
        "source_type": "generated",
        "original_or_transformed": "synthetic_fresh",
        "verification_status": "pending",
        "question_type": "di",
        "generator_id": "gen_grouped_di_set",
        "difficulty": "moderate",
        "difficulty_basis": "multi_factor_v2",
        "estimated_solving_time_sec": 45,
    }

    q1 = {
        **base_meta,
        "question_id": f"{group_id}_q1",
        "archetype": "grouped_di_average",
        "question_text": "What is the average production (in thousand units) of Company A over the five years?",
        "option_a": q1_opts[0], "option_b": q1_opts[1], "option_c": q1_opts[2], "option_d": q1_opts[3],
        "correct_answer": q1_ans,
        "detailed_explanation": f"Total for Company A = {' + '.join(map(str, series_a))} = {sum_a}. Average = {sum_a} / 5 = {avg_a:g}.",
        "shortcut_method": "Sum deviations from 200 and divide by 5.",
        "diagram_spec": chart_spec if chart_kind in ("bar", "line") else None,
        "table_json": table_json if chart_kind == "table" else None,
        "passage_text": shared_title,
        "metadata_json": {"solver_type": "grouped_di_avg", "params": {"values": series_a, "expected": avg_a}},
    }
    q2 = {
        **base_meta,
        "question_id": f"{group_id}_q2",
        "archetype": "grouped_di_ratio",
        "question_text": "What is the ratio of the output of Company A to that of Company B in the year 2023?",
        "option_a": q2_opts[0], "option_b": q2_opts[1], "option_c": q2_opts[2], "option_d": q2_opts[3],
        "correct_answer": q2_ans,
        "detailed_explanation": f"In 2023, Company A = {a3} and Company B = {b3}. Dividing by GCD {g} gives {ra} : {rb}.",
        "shortcut_method": "Cancel common trailing zeros first, then divide by the GCD.",
        "metadata_json": {"solver_type": "grouped_di_ratio", "params": {"a": a3, "b": b3, "expected": ratio_str}},
    }
    q3 = {
        **base_meta,
        "question_id": f"{group_id}_q3",
        "archetype": "grouped_di_diff",
        "question_text": "What is the absolute difference between the total 5-year output of Company A and Company B (in thousand units)?",
        "option_a": q3_opts[0], "option_b": q3_opts[1], "option_c": q3_opts[2], "option_d": q3_opts[3],
        "correct_answer": q3_ans,
        "detailed_explanation": f"Total A = {sum_a}, Total B = {sum_b}. Absolute difference = |{sum_a} − {sum_b}| = {diff_ab}.",
        "shortcut_method": "Compute year-wise differences (A − B) and sum them.",
        "metadata_json": {"solver_type": "grouped_di_diff", "params": {"sum_a": sum_a, "sum_b": sum_b, "expected": diff_ab}},
    }

    return {
        "group_id": group_id,
        "group_type": "grouped_di",
        "title": shared_title,
        "chart_spec": chart_spec,
        "table_json": table_json,
        "questions": [q1, q2, q3],
    }


CLOZE_PASSAGES = [
    {
        "id": "cloze_urban_trees",
        "passage": (
            "Urban trees do far more than add beauty to city streets. They (1) ____ shade during hot summers, "
            "lowering street temperatures by several degrees. Their leaves (2) ____ fine dust and absorb harmful gases, "
            "improving local air quality. Studies also show that neighbourhoods with healthy tree cover (3) ____ lower "
            "rates of heat stress. (4) ____ these clear benefits, rapid construction often reduces green spaces. "
            "Cities must therefore (5) ____ long-term planting programmes."
        ),
        "blanks": [
            ("provide", ["provide", "refuse", "prevent", "avoid"], "Trees 'provide' shade; the other verbs convey the opposite."),
            ("trap", ["trap", "emit", "create", "scatter"], "Leaves 'trap' fine dust particles from the air."),
            ("experience", ["experience", "deny", "reject", "invent"], "Neighbourhoods 'experience' lower rates of heat stress."),
            ("Despite", ["Despite", "Although", "Because", "Unless"], "'Despite' is followed by the noun phrase 'these clear benefits'."),
            ("sustain", ["sustain", "abandon", "delay", "ignore"], "Cities must 'sustain' (maintain) long-term planting programmes."),
        ],
    },
    {
        "id": "cloze_public_transport",
        "passage": (
            "Reliable public transport is essential for growing cities. When buses and metro trains run on (1) ____, "
            "commuters are more willing to leave private cars at home. This shift (2) ____ traffic congestion and cuts "
            "fuel consumption. Modern ticketing systems also make daily travel (3) ____ and faster. However, outer "
            "suburbs still (4) ____ adequate feeder routes. Expanding last-mile connectivity will (5) ____ more citizens "
            "to choose shared transit."
        ),
        "blanks": [
            ("time", ["time", "chance", "risk", "blame"], "The fixed idiom 'on time' means punctual."),
            ("reduces", ["reduces", "doubles", "worsens", "causes"], "Fewer private cars 'reduces' traffic congestion."),
            ("simpler", ["simpler", "heavier", "louder", "narrower"], "Modern ticketing makes travel 'simpler' and faster."),
            ("lack", ["lack", "boast", "waste", "prove"], "Outer suburbs 'lack' (do not have enough) feeder routes."),
            ("encourage", ["encourage", "forbid", "punish", "discourage"], "Better connectivity will 'encourage' citizens to use transit."),
        ],
    },
    {
        "id": "cloze_solar_villages",
        "passage": (
            "Solar microgrids have transformed daily life in remote villages. Instead of relying on costly diesel generators, "
            "families now (1) ____ clean electricity from rooftop panels. Local shops stay open longer, and children can "
            "(2) ____ after sunset under bright LED lamps. Small farmers also use solar pumps to (3) ____ their fields "
            "during dry months. Maintenance technicians trained within the village (4) ____ that minor faults are fixed "
            "quickly. Clean energy has thus (5) ____ both household incomes and rural health."
        ),
        "blanks": [
            ("receive", ["receive", "avoid", "refuse", "forget"], "Families 'receive' clean electricity from rooftop panels."),
            ("study", ["study", "sleep", "wander", "hide"], "Children can 'study' after sunset under LED lamps."),
            ("irrigate", ["irrigate", "abandon", "harvest", "burn"], "Solar pumps are used to 'irrigate' fields."),
            ("ensure", ["ensure", "doubt", "prevent", "delay"], "Technicians 'ensure' that minor faults are fixed quickly."),
            ("improved", ["improved", "damaged", "ignored", "reduced"], "Clean energy has 'improved' incomes and health."),
        ],
    },
    {
        "id": "cloze_digital_literacy",
        "passage": (
            "Digital literacy has become as important as reading and writing. Citizens who know how to (1) ____ online "
            "portals can access government services without standing in long queues. At the same time, users must learn to "
            "(2) ____ suspicious links and fake messages. Sharing passwords with strangers can (3) ____ serious financial "
            "loss. Community centres are now (4) ____ free workshops for senior citizens. With basic training, everyone "
            "can (5) ____ safely in the digital economy."
        ),
        "blanks": [
            ("navigate", ["navigate", "destroy", "escape", "block"], "'Navigate' online portals means to use them effectively."),
            ("spot", ["spot", "trust", "forward", "copy"], "Users must learn to 'spot' (detect) suspicious links."),
            ("cause", ["cause", "cure", "prevent", "solve"], "Sharing passwords can 'cause' serious financial loss."),
            ("conducting", ["conducting", "cancelling", "hiding", "closing"], "Centres are 'conducting' free workshops."),
            ("participate", ["participate", "vanish", "hesitate", "retire"], "Everyone can 'participate' safely in the digital economy."),
        ],
    },
    {
        "id": "cloze_soil_conservation",
        "passage": (
            "Healthy soil is the foundation of sustainable agriculture. Overusing chemical fertilisers gradually (1) ____ "
            "natural nutrients from the topsoil. Farmers who adopt crop rotation help (2) ____ fertility without heavy "
            "spending. Planting cover crops during the off-season also (3) ____ wind and water erosion. Soil testing labs "
            "guide growers on the (4) ____ amount of nutrients each field needs. Protecting soil today will (5) ____ food "
            "security for future generations."
        ),
        "blanks": [
            ("depletes", ["depletes", "enriches", "protects", "doubles"], "Overuse 'depletes' (exhausts) natural nutrients."),
            ("restore", ["restore", "damage", "erase", "forbid"], "Crop rotation helps 'restore' soil fertility."),
            ("prevents", ["prevents", "invites", "speeds", "creates"], "Cover crops 'prevent' wind and water erosion."),
            ("exact", ["exact", "wrong", "random", "excess"], "Labs guide growers on the 'exact' amount needed."),
            ("safeguard", ["safeguard", "threaten", "weaken", "neglect"], "Protecting soil will 'safeguard' food security."),
        ],
    },
    {
        "id": "cloze_public_libraries",
        "passage": (
            "Public libraries serve as welcoming spaces for lifelong learning. Unlike commercial cafes, they (1) ____ "
            "visitors to read and study without spending money. Many branches now (2) ____ digital archives alongside "
            "printed books and newspapers. Students preparing for competitive exams (3) ____ quiet reading rooms every "
            "morning. (4) ____ the rise of smartphones, the demand for peaceful study spaces remains strong. Investing in "
            "libraries helps communities (5) ____ a culture of curiosity."
        ),
        "blanks": [
            ("allow", ["allow", "forbid", "force", "warn"], "Libraries 'allow' visitors to study without spending money."),
            ("offer", ["offer", "hide", "delete", "refuse"], "Branches 'offer' digital archives alongside printed books."),
            ("occupy", ["occupy", "desert", "avoid", "break"], "Students 'occupy' (fill/use) quiet reading rooms."),
            ("Despite", ["Despite", "Because", "Although", "Unless"], "'Despite' is followed by the noun phrase 'the rise of smartphones'."),
            ("build", ["build", "destroy", "halt", "ban"], "Libraries help communities 'build' a culture of curiosity."),
        ],
    },
    {
        "id": "cloze_wetlands",
        "passage": (
            "Urban wetlands act like natural sponges during heavy monsoon rains. They (1) ____ excess stormwater and "
            "slowly recharge underground aquifers. Migratory birds also (2) ____ on these shallow waters for food and "
            "shelter each winter. Unfortunately, unplanned dumping of waste has (3) ____ many lakes across growing towns. "
            "Restoring marshlands is far more (4) ____ than building expensive concrete drains. Local volunteers and "
            "civic bodies must (5) ____ together to protect these vital ecosystems."
        ),
        "blanks": [
            ("absorb", ["absorb", "reject", "evaporate", "scatter"], "Sponges 'absorb' excess stormwater."),
            ("depend", ["depend", "flee", "ignore", "oppose"], "Birds 'depend' on these waters for food and shelter."),
            ("shrunk", ["shrunk", "expanded", "cleaned", "saved"], "Dumping waste has 'shrunk' many lakes."),
            ("effective", ["effective", "harmful", "useless", "careless"], "Restoring marshlands is more 'effective' than concrete drains."),
            ("work", ["work", "argue", "separate", "compete"], "Volunteers and civic bodies must 'work' together."),
        ],
    },
    {
        "id": "cloze_handicrafts",
        "passage": (
            "Traditional handicrafts reflect the rich heritage of rural artisans. Each woven shawl or carved wooden bowl "
            "(1) ____ weeks of patient skill passed down through generations. However, cheap factory goods often (2) ____ "
            "handmade items in urban markets. Online craft platforms now help artisans (3) ____ buyers directly without "
            "middlemen. Fair pricing ensures that younger workers (4) ____ pride in learning these crafts. Supporting "
            "local artisans keeps regional art forms (5) ____."
        ),
        "blanks": [
            ("requires", ["requires", "wastes", "avoids", "forgets"], "Each piece 'requires' weeks of patient skill."),
            ("undercut", ["undercut", "support", "praise", "protect"], "Cheap factory goods 'undercut' handmade items on price."),
            ("reach", ["reach", "hide", "block", "leave"], "Online platforms help artisans 'reach' buyers directly."),
            ("take", ["take", "lose", "fear", "hate"], "The fixed idiom is 'take pride in'."),
            ("alive", ["alive", "absent", "silent", "broken"], "Supporting artisans keeps art forms 'alive'."),
        ],
    },
    {
        "id": "cloze_sleep_health",
        "passage": (
            "Consistent sleep is one of the simplest ways to protect daily health. During deep rest, the brain (1) ____ "
            "new memories and clears out metabolic waste. Skipping sleep to study late at night often (2) ____ focus and "
            "slows recall the next morning. Bright phone screens before bedtime can (3) ____ the body's natural sleep "
            "hormone. Keeping a fixed wake-up hour helps (4) ____ the internal body clock. Seven to eight hours of rest "
            "will (5) ____ both energy and mood."
        ),
        "blanks": [
            ("organises", ["organises", "erases", "ignores", "breaks"], "During sleep, the brain 'organises' new memories."),
            ("reduces", ["reduces", "sharpens", "doubles", "proves"], "Skipping sleep 'reduces' focus the next morning."),
            ("disrupt", ["disrupt", "assist", "reward", "clean"], "Bright screens can 'disrupt' the natural sleep hormone."),
            ("regulate", ["regulate", "damage", "stop", "confuse"], "A fixed wake-up hour helps 'regulate' the body clock."),
            ("boost", ["boost", "drain", "harm", "limit"], "Adequate rest will 'boost' energy and mood."),
        ],
    },
    {
        "id": "cloze_river_revival",
        "passage": (
            "Community-led river revival projects have shown encouraging results across dry districts. Villagers begin by "
            "(1) ____ silt from blocked check dams before the monsoon arrives. Once rainwater is (2) ____, nearby wells "
            "gradually regain their water levels. Farmers can then (3) ____ a second winter crop without over-drawing "
            "deep groundwater. Local women's groups often (4) ____ water-sharing rules to prevent waste. Within a few "
            "seasons, barren streams (5) ____ into reliable lifelines."
        ),
        "blanks": [
            ("clearing", ["clearing", "dumping", "hiding", "burning"], "Villagers begin by 'clearing' silt from check dams."),
            ("stored", ["stored", "wasted", "spilled", "ignored"], "Once rainwater is 'stored', wells regain water levels."),
            ("cultivate", ["cultivate", "forbid", "destroy", "neglect"], "Farmers can 'cultivate' a second winter crop."),
            ("enforce", ["enforce", "break", "forget", "oppose"], "Groups 'enforce' water-sharing rules."),
            ("turn", ["turn", "shrink", "fade", "freeze"], "Barren streams 'turn' into reliable lifelines."),
        ],
    },
    {
        "id": "cloze_railway_freight",
        "passage": (
            "Dedicated freight corridors are reshaping how goods move across the country. By separating heavy cargo trains "
            "from passenger lines, railways can (1) ____ average speeds significantly. Factories located far from ports "
            "now (2) ____ raw materials on predictable schedules. Faster transit also helps (3) ____ spoilage of fresh "
            "farm produce. (4) ____ high initial construction costs, long-term logistics savings remain substantial. "
            "Cleaner electric locomotives further (5) ____ carbon emissions per tonne carried."
        ),
        "blanks": [
            ("raise", ["raise", "drop", "halt", "hide"], "Separating lines helps 'raise' average speeds."),
            ("receive", ["receive", "lose", "cancel", "reject"], "Factories 'receive' raw materials on predictable schedules."),
            ("reduce", ["reduce", "double", "invite", "cause"], "Faster transit helps 'reduce' spoilage."),
            ("Despite", ["Despite", "Although", "Because", "Unless"], "'Despite' precedes the noun phrase 'high initial construction costs'."),
            ("lower", ["lower", "boost", "create", "ignore"], "Electric locomotives 'lower' carbon emissions."),
        ],
    },
    {
        "id": "cloze_museum_archives",
        "passage": (
            "Digitising museum collections opens historical treasures to students everywhere. High-resolution scans "
            "(1) ____ fragile manuscripts from repeated handling in reading rooms. Researchers can zoom into faded ink "
            "and (2) ____ details invisible to the naked eye. Online catalogues also (3) ____ schools in small towns to "
            "explore national heritage. However, curators must (4) ____ strict metadata standards so records stay "
            "searchable. Careful preservation ensures that shared history (5) ____ accessible for decades."
        ),
        "blanks": [
            ("protect", ["protect", "expose", "burn", "tear"], "Scans 'protect' fragile manuscripts from repeated handling."),
            ("examine", ["examine", "erase", "avoid", "forget"], "Researchers can 'examine' faded details."),
            ("enable", ["enable", "forbid", "prevent", "warn"], "Catalogues 'enable' schools to explore heritage."),
            ("follow", ["follow", "break", "ignore", "delay"], "Curators must 'follow' strict metadata standards."),
            ("remains", ["remains", "vanishes", "fails", "stops"], "Preservation ensures history 'remains' accessible."),
        ],
    },
    {
        "id": "cloze_coral_reefs",
        "passage": (
            "Coral reefs support nearly a quarter of all marine species despite covering a tiny fraction of the ocean "
            "floor. Rising sea temperatures can (1) ____ corals to expel the tiny algae that give them colour and food. "
            "When bleaching persists, entire reef colonies (2) ____ to recover. Coastal towns also lose a natural "
            "barrier that (3) ____ shorelines from severe storm waves. Marine biologists are now (4) ____ heat-tolerant "
            "coral nurseries in shallow lagoons. Reducing ocean pollution will (5) ____ these fragile reefs a fighting chance."
        ),
        "blanks": [
            ("force", ["force", "forbid", "prevent", "help"], "Warming waters 'force' corals to expel algae."),
            ("struggle", ["struggle", "thrive", "celebrate", "rush"], "Colonies 'struggle' to recover after prolonged bleaching."),
            ("shields", ["shields", "exposes", "pushes", "drags"], "Reefs 'shield' shorelines from storm waves."),
            ("testing", ["testing", "burning", "banning", "hiding"], "Biologists are 'testing' heat-tolerant nurseries."),
            ("give", ["give", "deny", "steal", "cost"], "Reducing pollution will 'give' reefs a fighting chance."),
        ],
    },
    {
        "id": "cloze_small_savings",
        "passage": (
            "Building an emergency fund is a practical habit for every household. Setting aside even a modest sum each "
            "month helps families (1) ____ sudden medical bills without borrowing at high interest. Automated bank "
            "transfers make saving (2) ____ because the money moves before daily spending begins. Financial planners "
            "usually (3) ____ keeping at least three months of living expenses in a liquid account. (4) ____ unexpected "
            "income dips, this cushion brings peace of mind. Over time, steady discipline (5) ____ lasting financial resilience."
        ),
        "blanks": [
            ("handle", ["handle", "create", "ignore", "invite"], "Savings help families 'handle' sudden medical bills."),
            ("effortless", ["effortless", "risky", "painful", "costly"], "Automated transfers make saving 'effortless'."),
            ("recommend", ["recommend", "forbid", "oppose", "doubt"], "Planners 'recommend' keeping three months of expenses."),
            ("During", ["During", "Without", "Unless", "Between"], "'During' unexpected income dips, the cushion helps."),
            ("builds", ["builds", "breaks", "wastes", "hides"], "Discipline 'builds' lasting financial resilience."),
        ],
    },
    {
        "id": "cloze_wind_energy",
        "passage": (
            "Offshore wind farms capture stronger and steadier breezes than land-based turbines. Engineers anchor tall "
            "steel towers to the seabed where winds (1) ____ consistently throughout the year. Subsea cables then "
            "(2) ____ the generated power directly to coastal grid stations. Although installation requires specialised "
            "vessels, operating costs (3) ____ low once turbines are spinning. Fishing communities and energy planners "
            "often (4) ____ to map safe maritime corridors. Offshore wind is rapidly (5) ____ a pillar of clean power."
        ),
        "blanks": [
            ("blow", ["blow", "freeze", "sink", "fade"], "Winds 'blow' consistently offshore."),
            ("carry", ["carry", "block", "waste", "split"], "Cables 'carry' generated power to coastal stations."),
            ("remain", ["remain", "spike", "vanish", "fail"], "Operating costs 'remain' low once installed."),
            ("collaborate", ["collaborate", "quarrel", "refuse", "retire"], "Communities and planners 'collaborate' on corridors."),
            ("becoming", ["becoming", "leaving", "stopping", "avoiding"], "Offshore wind is 'becoming' a pillar of clean power."),
        ],
    },
    {
        "id": "cloze_food_labels",
        "passage": (
            "Reading nutrition labels carefully helps shoppers make healthier choices at the grocery store. The "
            "ingredient list (1) ____ items in descending order by weight, so the first three entries matter most. "
            "Packaged snacks that claim to be low-fat sometimes (2) ____ extra sugar to preserve flavour. Checking the "
            "serving size prevents buyers from (3) ____ total calories in a packet. Health authorities now (4) ____ "
            "clear front-of-pack warnings for excess salt. Informed consumers can easily (5) ____ misleading marketing claims."
        ),
        "blanks": [
            ("lists", ["lists", "hides", "deletes", "bans"], "The ingredient panel 'lists' items by weight."),
            ("contain", ["contain", "lack", "remove", "avoid"], "Low-fat snacks often 'contain' extra sugar."),
            ("underestimating", ["underestimating", "doubling", "inventing", "solving"], "Checking serving size avoids 'underestimating' calories."),
            ("encourage", ["encourage", "forbid", "cancel", "delay"], "Authorities 'encourage' clear front-of-pack warnings."),
            ("spot", ["spot", "trust", "repeat", "copy"], "Informed consumers can 'spot' misleading claims."),
        ],
    },
    {
        "id": "cloze_mountain_trails",
        "passage": (
            "High-altitude trekking trails require careful preparation before departure. Hikers should (1) ____ their "
            "ascent gradually so the body can adjust to thinner air. Carrying reusable water bottles helps (2) ____ "
            "plastic litter along fragile mountain slopes. Local guides know how weather conditions can (3) ____ within "
            "minutes near exposed ridges. (4) ____ scenic views reward every climb, safety always comes first. "
            "Responsible tourism keeps alpine villages (5) ____ and welcoming."
        ),
        "blanks": [
            ("pace", ["pace", "rush", "skip", "abandon"], "Hikers should 'pace' their ascent gradually."),
            ("prevent", ["prevent", "spread", "create", "double"], "Reusable bottles help 'prevent' plastic litter."),
            ("shift", ["shift", "freeze", "wait", "stop"], "Mountain weather can 'shift' within minutes."),
            ("While", ["While", "Because", "Unless", "Despite"], "'While' introduces the contrast clause 'scenic views reward...'."),
            ("clean", ["clean", "crowded", "broken", "noisy"], "Responsible tourism keeps villages 'clean' and welcoming."),
        ],
    },
    {
        "id": "cloze_science_fairs",
        "passage": (
            "School science fairs spark curiosity far beyond textbook memorisation. When students design their own "
            "experiments, they learn how to (1) ____ a clear hypothesis and test it fairly. Even a failed prototype "
            "can (2) ____ valuable lessons about measurement and design. Teachers who mentor teams (3) ____ young "
            "learners to ask bold questions. Parents visiting the exhibition hall often (4) ____ how everyday "
            "materials solve practical problems. Such hands-on events (5) ____ future engineers and researchers."
        ),
        "blanks": [
            ("form", ["form", "erase", "guess", "hide"], "Students learn to 'form' a clear hypothesis."),
            ("teach", ["teach", "block", "waste", "deny"], "A failed prototype can 'teach' valuable lessons."),
            ("inspire", ["inspire", "forbid", "punish", "ignore"], "Mentors 'inspire' learners to ask bold questions."),
            ("discover", ["discover", "forget", "refuse", "avoid"], "Parents 'discover' how everyday materials solve problems."),
            ("nurture", ["nurture", "discourage", "halt", "limit"], "Hands-on events 'nurture' future engineers."),
        ],
    },
    {
        "id": "cloze_bicycle_lanes",
        "passage": (
            "Protected bicycle lanes make short urban commutes safer and cleaner. When riders have a dedicated path "
            "separated from fast cars, more residents (1) ____ cycling to work or school. Physical barriers along the "
            "kerb (2) ____ parked vehicles from blocking the lane. Cities that expand bike networks often (3) ____ "
            "noticeable drops in morning traffic delays. (4) ____ rainy weeks may reduce ridership briefly, well-drained "
            "paths stay usable year-round. Safe streets ultimately (5) ____ every road user."
        ),
        "blanks": [
            ("choose", ["choose", "fear", "ban", "avoid"], "More residents 'choose' cycling when lanes are protected."),
            ("stop", ["stop", "invite", "help", "allow"], "Barriers 'stop' parked vehicles from blocking the lane."),
            ("witness", ["witness", "ignore", "cause", "deny"], "Cities 'witness' noticeable drops in traffic delays."),
            ("Although", ["Although", "Despite", "Because", "Unless"], "'Although' precedes the clause 'rainy weeks may reduce...'."),
            ("benefit", ["benefit", "harm", "delay", "divide"], "Safe streets 'benefit' every road user."),
        ],
    },
    {
        "id": "cloze_rainwater_harvest",
        "passage": (
            "Rooftop rainwater harvesting offers a practical answer to seasonal water shortages. Simple mesh filters "
            "(1) ____ leaves and dust before runoff enters underground storage tanks. During dry summer months, "
            "households can (2) ____ this stored supply for gardening and cleaning. Schools that install collection "
            "systems also (3) ____ students about water conservation in everyday life. (4) ____ initial plumbing "
            "expenses are modest, the long-term savings on water bills are clear. Every drop saved helps (5) ____ "
            "pressure on municipal pipelines."
        ),
        "blanks": [
            ("trap", ["trap", "release", "create", "melt"], "Mesh filters 'trap' leaves and dust."),
            ("use", ["use", "waste", "forbid", "spill"], "Households can 'use' stored supply for gardening."),
            ("educate", ["educate", "mislead", "punish", "ignore"], "Schools 'educate' students about conservation."),
            ("Although", ["Although", "Despite", "Unless", "Because"], "'Although' precedes the clause 'initial plumbing expenses are modest'."),
            ("ease", ["ease", "raise", "double", "break"], "Saving water helps 'ease' pressure on pipelines."),
        ],
    },
]


def gen_grouped_cloze_set(rng: random.Random, start_idx: int, mock_number: int = 0, series_number: int = 1) -> dict[str, Any]:
    """Generate 1 shared passage + 5 consecutive single-word blank MCQs."""
    offset = (series_number - 1) * 10 + (mock_number - 1 if mock_number > 0 else rng.randint(0, 99))
    tpl = CLOZE_PASSAGES[offset % len(CLOZE_PASSAGES)]
    group_id = f"v2_grp_cloze_{start_idx}_{rng.randint(1000,9999)}"
    questions = []
    for b_idx, (correct_w, raw_opts, exp) in enumerate(tpl["blanks"], 1):
        opts = list(raw_opts)
        rng.shuffle(opts)
        ans = ["A", "B", "C", "D"][opts.index(correct_w)]
        questions.append({
            "question_id": f"{group_id}_b{b_idx}",
            "section": "english",
            "subject": "English Comprehension",
            "topic": "Cloze Test & Comprehension",
            "subtopic": "5-Blank Cloze Passage",
            "archetype": "grouped_cloze_blank",
            "question_type": "grouped_passage",
            "group_type": "grouped_cloze",
            "generator_id": "gen_grouped_cloze_set",
            "group_id": group_id,
            "passage_group_id": group_id,
            "passage_text": tpl["passage"] if b_idx == 1 else None,
            "question_text": f"Select the most appropriate option to fill in blank ({b_idx}).",
            "option_a": opts[0], "option_b": opts[1], "option_c": opts[2], "option_d": opts[3],
            "correct_answer": ans,
            "detailed_explanation": exp,
            "difficulty": "easy" if b_idx in (1, 2, 5) else "moderate",
            "difficulty_basis": "multi_factor_v2",
            "estimated_solving_time_sec": 25,
            "source_id": "synthetic_parametric_engine",
            "source_type": "generated",
            "original_or_transformed": "synthetic_fresh",
            "verification_status": "pending",
            "metadata_json": {"solver_type": "grouped_cloze_blank", "blank_num": b_idx},
        })
    return {
        "group_id": group_id,
        "group_type": "grouped_cloze",
        "passage": tpl["passage"],
        "questions": questions,
    }

