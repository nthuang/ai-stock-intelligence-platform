"""LangChain tool metadata and invocation, always through the scoped financial registry."""
from pydantic import Field,StringConstraints
from typing import Annotated
from langchain_core.tools import StructuredTool
from backend.agents.state import Contract
from backend.agents.tools import OWNERS


class CompaniesInput(Contract):
    companies: list[str] = Field(min_length=1,max_length=4)


class FilingInput(CompaniesInput):
    query: str | None = Field(default=None,max_length=2000)
    accession: str | None = Field(default=None,max_length=64)
    section: str | None = Field(default=None,max_length=160)
    accessions: list[Annotated[str,StringConstraints(max_length=64)]] = Field(default_factory=list,max_length=2)


def scoped_tools(registry,domain):
    result={}
    for name,owner in OWNERS.items():
        if owner!=domain: continue
        def invoke(companies, *, _name=name, **arguments):
            return registry.execute(domain,{'name':_name,'companies':companies,**arguments}).model_dump(mode='json')
        result[name]=StructuredTool.from_function(func=invoke,name=name,args_schema=FilingInput if name.startswith('filing_') else CompaniesInput,
            description=(f'Read the already authorized immutable portfolio snapshot with {name}; no IDs or transaction writes may be selected by the model.' if name.startswith('portfolio_') else
                         f'Read bounded {domain} evidence using {name}. Only approved companies; cutoff and reporting period are fixed by the request.'))
    return result
