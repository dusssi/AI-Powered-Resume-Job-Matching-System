def create_job_text(job: dict) -> str:
    return f"""
Job Title: {job.get('title', '')}
Company: {job.get('company', '')}
Location: {job.get('location', '')}
Category: {job.get('category', '')}
Contract Type: {job.get('contract_time', '')}

Job Description:
{job.get('description', '')}
""".strip()