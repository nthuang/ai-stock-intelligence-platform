"""LangChain tool metadata and invocation, always through the scoped financial registry."""
from pydantic import Field
from langchain_core.tools import StructuredTool
from backend.agents.state import Contract
from backend.agents.tools import OWNERS


class CompaniesInput(Contract):
    companies: list[str] = Field(min_length=1,max_length=4)


def scoped_tools(registry,domain):
    result={}
    for name,owner in OWNERS.items():
        if owner!=domain: continue
        def invoke(companies, *, _name=name):
            return registry.execute(domain,{'name':_name,'companies':companies}).model_dump(mode='json')
        result[name]=StructuredTool.from_function(func=invoke,name=name,args_schema=CompaniesInput,
            description=f'Read bounded {domain} evidence using {name}. Only approved companies; cutoff and reporting period are fixed by the request.')
    return result
