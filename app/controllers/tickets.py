from typing import Annotated
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError

from app.templates import templates
from app.models.enums import Status, Priority, Category
from app.schemas.ticket import TicketIn
from app.schemas.comment import CommentIn
from app.repositories.ticket_repository import TicketRepository, get_ticket_repository, InvalidReferenceError
from app.repositories.customer_repository import CustomerRepository, get_customer_repository
from app.repositories.agent_repository import AgentRepository, get_agent_repository
from app.repositories.comment_repository import CommentRepository, get_comment_repository
from app.services.triage_service import TriageService, get_triage_service

router = APIRouter(prefix="/tickets")

Tickets = Annotated[TicketRepository, Depends(get_ticket_repository)]
Customers = Annotated[CustomerRepository, Depends(get_customer_repository)]
Agents = Annotated[AgentRepository, Depends(get_agent_repository)]
Comments = Annotated[CommentRepository, Depends(get_comment_repository)]
Triage = Annotated[TriageService, Depends(get_triage_service)]

def render_form(request, ticket, form, errors, customers: Customers, agents: Agents, status_code=200):
    """Render the ticket form with everything its dropdowns need."""
    return templates.TemplateResponse(
        request=request, name="tickets/form.html",
        context={
            "ticket": ticket, "form": form, "errors": errors,
            "customers": customers.list_all(), "agents": agents.list_all(),
            "priorities": list(Priority), "categories": list(Category),
        },
        status_code=status_code,
    )


def parse_enum(enum_cls, value: str):
    """Turn a filter value like 'High' into Priority.HIGH; an empty or unknown value means no filter."""
    if not value:
        return None
    try:
        return enum_cls(value)
    except ValueError:
        return None

@router.get("")
def list_tickets(request: Request, tickets: Tickets, status: str = "", priority: str = ""):
    result = tickets.list_all(
        status=parse_enum(Status, status),
        priority=parse_enum(Priority, priority)
    )
    return templates.TemplateResponse(
        request=request,
        name="tickets/list.html",
        context={
            "tickets": result,
            "statuses": list(Status),
            "priorities": list(Priority),
            "selected_status": status,
            "selected_priority": priority
        }
    )

@router.get("/new")
def new_ticket_form(request: Request, customers: Customers, agents: Agents):
    return render_form(request, ticket=None, form={}, errors={}, customers=customers, agents=agents)

@router.post("")
def create_ticket(
    request: Request, tickets: Tickets, customers: Customers, agents: Agents,
    title: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
    priority: Annotated[str, Form()] = "",
    category: Annotated[str, Form()] = "",
    customer_id: Annotated[str, Form()] = "",
    assigned_agent_id: Annotated[str, Form()] = ""):

    form = {"title": title, "description": description, "priority": priority,
            "category": category, "customer_id": customer_id, "assigned_agent_id": assigned_agent_id}

    errors = {}
    try:
        data = TicketIn(**form)
    except ValidationError as e:
        errors = {err["loc"][0]: err["msg"] for err in e.errors()}
        return render_form(request, ticket=None, form=form, errors=errors, customers=customers, agents=agents, status_code=400)

    if customers.get(data.customer_id) is None:
        errors["customer_id"] = "Unknown customer"
    if agents.get(data.assigned_agent_id) is None:
        errors["assigned_agent_id"] = "Unknown agent"
    if errors:
        return render_form(request, None, form, errors, customers, agents, status_code=400)

    tickets.create(data)
    return RedirectResponse("/tickets", status_code=303)

@router.get("/{ticket_id}")
def ticket_detail(ticket_id: int, request: Request, tickets: Tickets):
    ticket = tickets.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404)
    return templates.TemplateResponse(
        request=request, name="tickets/detail.html",
        context={"ticket": ticket, "comment_error": None}
    )

@router.get("/{ticket_id}/edit")
def edit_ticket_form(ticket_id: int, request: Request, tickets: Tickets, customers: Customers, agents: Agents):
    ticket = tickets.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404)
    form = {
        "title": ticket.title,
        "description": ticket.description,
        "priority": ticket.priority.value,
        "category": ticket.category.value,
        "customer_id": ticket.customer_id,
        "assigned_agent_id": ticket.assigned_agent_id,
    }
    return render_form(request, ticket=ticket, form=form, errors={}, customers=customers, agents=agents)

@router.post("/{ticket_id}")
def update_ticket(
    request: Request, ticket_id: int, tickets: Tickets, customers: Customers, agents: Agents,
    title: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
    priority: Annotated[str, Form()] = "",
    category: Annotated[str, Form()] = "",
    customer_id: Annotated[str, Form()] = "",
    assigned_agent_id: Annotated[str, Form()] = ""):

    ticket = tickets.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404)

    form = {"title": title, "description": description, "priority": priority,
            "category": category, "customer_id": customer_id, "assigned_agent_id": assigned_agent_id}

    errors = {}
    try:
        data = TicketIn(**form)
    except ValidationError as e:
        errors = {err["loc"][0]: err["msg"] for err in e.errors()}
        return render_form(request, ticket=ticket, form=form, errors=errors, customers=customers, agents=agents, status_code=400)

    if customers.get(data.customer_id) is None:
        errors["customer_id"] = "Unknown customer"
    if agents.get(data.assigned_agent_id) is None:
        errors["assigned_agent_id"] = "Unknown agent"
    if errors:
        return render_form(request, ticket, form, errors, customers, agents, status_code=400)

    tickets.update(ticket, data)
    return RedirectResponse("/tickets", status_code=303)


@router.post("/{ticket_id}/delete")
def delete_ticket(ticket_id: int, tickets: Tickets):
    ticket = tickets.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404)
    tickets.delete(ticket)
    return RedirectResponse("/tickets", status_code=303)

@router.post("/{ticket_id}/comments")
def add_comment(
    ticket_id: int, request: Request, tickets: Tickets, comments: Comments,
    body: Annotated[str, Form()] = "",
):
    ticket = tickets.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404)

    try:
        data = CommentIn(body=body)
    except ValidationError:
        return templates.TemplateResponse(
            request=request, name="tickets/detail.html",
            context={"ticket": ticket, "comment_error": "Comment cannot be empty"},
            status_code=400,
        )

    
    comments.create(ticket.id, ticket.assigned_agent_id, data)
    return RedirectResponse(f"/tickets/{ticket_id}", status_code=303)

@router.get("/{ticket_id}/triage")
def triage_ticket(ticket_id: int, request: Request, tickets: Tickets, triage: Triage):
    ticket = tickets.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404)
    suggestion, used_fallback = triage.suggest(ticket)
    return templates.TemplateResponse(
        request=request, name="tickets/triage.html",
        context={"ticket": ticket, "suggestion": suggestion, "used_fallback": used_fallback},
    )


@router.post("/{ticket_id}/triage/accept")
def accept_triage(
    ticket_id: int, tickets: Tickets,
    category: Annotated[str, Form()] = "",
    priority: Annotated[str, Form()] = "",
):
    ticket = tickets.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404)
    cat = parse_enum(Category, category)
    prio = parse_enum(Priority, priority)
    if cat is None or prio is None:
        raise HTTPException(status_code=400, detail="Invalid category or priority")
    tickets.apply_triage(ticket, cat, prio)
    return RedirectResponse(f"/tickets/{ticket_id}", status_code=303)