"""Admin reading lab: choose an agent, draw its deck and interpret the cards."""

import json
import time

from django.contrib import admin
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse

from core.models import Agent, Reading, Spread
from core.services import deck, reading

SESSION_KEYS = (
    "lab_agent",
    "lab_deck",
    "lab_spread",
    "lab_questions",
    "lab_situation",
    "lab_cards",
    "lab_chat",
    "lab_fake",
    "lab_ab",
)
DRAW_KEYS = (
    "lab_deck",
    "lab_spread",
    "lab_questions",
    "lab_situation",
    "lab_cards",
    "lab_chat",
    "lab_fake",
)


def _clear(request):
    for key in SESSION_KEYS:
        request.session.pop(key, None)


def _clear_draw(request):
    """Drop the drawn cards and the reading, keeping the selected agent."""
    for key in DRAW_KEYS:
        request.session.pop(key, None)


def _active_spreads():
    return list(Spread.objects.filter(active=True))


def _active_agents():
    return list(Agent.objects.filter(active=True).order_by("id"))


def _selected(request, spreads, stored):
    slug = request.GET.get("spread") or request.POST.get("spread") or stored
    for spread in spreads:
        if spread.slug == slug:
            return spread
    return spreads[0] if spreads else None


def _selected_agent(request, agents, stored):
    slug = request.GET.get("agent") or request.POST.get("agent") or stored
    for agent in agents:
        if agent.slug == slug:
            return agent
    return agents[0] if agents else None


def _question_fields(spread):
    return [f"question_{index}" for index in range(1, spread.question_count() + 1)]


def _draw(spread, deck_obj):
    used = set()
    if spread.kind == Spread.Kind.NARRATIVE:
        cards = deck.draw_spread(spread, deck_obj, exclude=used)
        for card in cards:
            card["question_index"] = 0
        return cards
    cards = []
    if 0 in set(spread.positions.values_list("question_index", flat=True)):
        drawn = deck.draw_spread(spread, deck_obj, 0, exclude=used)
        used.update(card["id"] for card in drawn)
        for card in drawn:
            card["question_index"] = 0
        cards.extend(drawn)
    for index in range(1, spread.question_count() + 1):
        drawn = deck.draw_spread(spread, deck_obj, index, exclude=used)
        used.update(card["id"] for card in drawn)
        for card in drawn:
            card["question_index"] = index
        cards.extend(drawn)
    return cards


def _groups(spread, cards, questions):
    if not cards:
        return []
    if spread.kind == Spread.Kind.NARRATIVE:
        return [{"title": spread.name, "cards": cards}]
    groups = []
    time_cards = [card for card in cards if card["question_index"] == 0]
    if time_cards:
        labels = [card["position"] for card in time_cards]
        title = labels[0]
        if len(labels) > 1:
            title = ", ".join(labels[:-1]) + f" y {labels[-1]}"
        groups.append(
            {"title": title[0].upper() + title[1:], "cards": time_cards}
        )
    for index in range(1, spread.question_count() + 1):
        title = f"Pregunta {index}"
        question = questions.get(f"question_{index}", "")
        if question:
            title = f"{title}: {question}"
        groups.append(
            {
                "title": title,
                "cards": [card for card in cards if card["question_index"] == index],
            }
        )
    return groups


def _stored_cards(cards):
    keys = ("id", "name", "position", "reversed")
    return [{key: card[key] for key in keys} for card in cards]


def _save(spread, deck_obj, index, question, cards, result):
    Reading.objects.create(
        conversation=None,
        deck=deck_obj,
        spread=spread,
        question_index=index,
        question=question,
        cards=_stored_cards(cards),
        verdict=result.verdict,
        bubbles=result.bubbles,
        synthesis=result.synthesis,
    )


def _fake_complete(kind):
    def complete(messages):
        bubbles = ["Simulación sin coste: esta lectura no llamó a OpenRouter."]
        return json.dumps({"burbujas": bubbles}, ensure_ascii=False)

    return complete


def _read(agent, deck_obj, spread, cards, questions, situation, fake=False, binary_ab=False):
    prompt = reading.system_prompt(agent)
    catalog = deck.load(deck_obj)
    history = []
    results = []

    def call(question, group):
        trace = {"fake": fake}
        started = time.monotonic()
        result = reading.read(
            question,
            group,
            spread.kind,
            prompt=prompt,
            history=history,
            complete=_fake_complete(spread.kind) if fake else None,
            model=agent.model,
            trace=trace,
            catalog=catalog,
            client={"situation": situation} if situation else None,
            binary_ab=binary_ab,
        )
        trace["seconds"] = round(time.monotonic() - started, 2)
        return result, trace

    if spread.kind == Spread.Kind.NARRATIVE:
        question = situation or spread.name
        result, trace = call(question, cards)
        results.append((0, question, cards, result, trace))
    else:
        time_cards = [card for card in cards if card["question_index"] == 0]
        if time_cards:
            question = reading.TIME_QUESTION
            result, trace = call(question, time_cards)
            results.append((0, question, time_cards, result, trace))
            history.append({"question": question, "bubbles": result.bubbles})
        for index in range(1, spread.question_count() + 1):
            question = questions.get(f"question_{index}", "")
            group = [card for card in cards if card["question_index"] == index]
            result, trace = call(question, group)
            results.append((index, question, group, result, trace))
            history.append({"question": question, "bubbles": result.bubbles})

    if not fake:
        for index, question, group, result, trace in results:
            _save(spread, deck_obj, index, question, group, result)

    verdicts = dict(Reading.Verdict.choices)
    return [
        {
            "question": question,
            "bubbles": result.bubbles,
            "verdict": verdicts.get(result.verdict, ""),
            "synthesis": result.synthesis,
            "trace": trace,
        }
        for _, question, _, result, trace in results
    ]


def lab_view(request):
    spreads = _active_spreads()
    spread = _selected(request, spreads, request.session.get("lab_spread"))
    agents = _active_agents()
    agent = _selected_agent(request, agents, request.session.get("lab_agent"))
    if spread is None or agent is None:
        missing = "No hay tiradas activas." if spread is None else "No hay un agente activo."
        context = admin.site.each_context(request)
        context.update(
            {"spreads": [], "agents": [], "spread": None, "agent": None, "error": missing}
        )
        return render(request, "core/lab.html", context)
    deck_obj = agent.deck
    session_ok = (
        request.session.get("lab_spread") == spread.slug
        and request.session.get("lab_agent") == agent.slug
        and request.session.get("lab_deck") == deck_obj.slug
    )

    questions = request.session.get("lab_questions", {})
    situation = request.session.get("lab_situation", "")
    cards = request.session.get("lab_cards", [])
    chat = request.session.get("lab_chat", [])
    fake = request.session.get("lab_fake", False)
    binary_ab = request.session.get("lab_ab", False)
    error = ""

    if request.method == "POST":
        action = request.POST.get("action", "draw")
        if action == "clear":
            _clear(request)
            return redirect(
                f"{reverse('admin:core_lab')}?spread={spread.slug}&agent={agent.slug}"
            )
        if action == "read":
            fake = request.POST.get("fake") == "on"
            binary_ab = request.POST.get("binary_ab") == "on"
            if not session_ok or not cards:
                error = "Tira las cartas primero."
                cards = []
                questions = {}
                situation = ""
                chat = []
                _clear_draw(request)
                request.session["lab_agent"] = agent.slug
            else:
                try:
                    chat = _read(
                        agent,
                        deck_obj,
                        spread,
                        cards,
                        questions,
                        situation,
                        fake=fake,
                        binary_ab=binary_ab,
                    )
                except reading.llm.LlmError:
                    error = "El modelo no respondió; intenta de nuevo en un momento."
                except (RuntimeError, deck.DeckError) as exc:
                    error = str(exc)
                else:
                    request.session["lab_chat"] = chat
                    request.session["lab_fake"] = fake
                    request.session["lab_ab"] = binary_ab
        else:
            _clear(request)
            chat = []
            fake = False
            fields = _question_fields(spread)
            questions = {
                field: request.POST.get(field, "").strip() for field in fields
            }
            situation = request.POST.get("situation", "").strip()
            if fields and any(not value for value in questions.values()):
                error = "Escribe las preguntas."
                cards = []
            else:
                try:
                    cards = _draw(spread, deck_obj)
                except deck.DeckError as exc:
                    error = str(exc)
                    cards = []
                else:
                    request.session["lab_agent"] = agent.slug
                    request.session["lab_deck"] = deck_obj.slug
                    request.session["lab_spread"] = spread.slug
                    request.session["lab_questions"] = questions
                    request.session["lab_situation"] = situation
                    request.session["lab_cards"] = cards
    elif not session_ok:
        _clear_draw(request)
        request.session["lab_agent"] = agent.slug
        questions = {}
        situation = ""
        cards = []
        chat = []
        fake = False

    if not questions:
        questions = {field: "" for field in _question_fields(spread)}
    for card in cards:
        card["image"] = static(deck.card_image_path(deck_obj, card["id"]))

    context = admin.site.each_context(request)
    context.update(
        {
            "spreads": spreads,
            "spread": spread,
            "agents": agents,
            "agent": agent,
            "deck": deck_obj,
            "error": error,
            "question_rows": [
                (field, questions.get(field, "")) for field in _question_fields(spread)
            ],
            "situation": situation,
            "groups": _groups(spread, cards, questions),
            "chat": chat,
            "fake": fake,
            "binary_ab": binary_ab,
        }
    )
    return render(request, "core/lab.html", context)
