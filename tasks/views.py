import json
from django.shortcuts import render
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from ai_project_generator.core_agents.crew_orchestrator import generate_project_plan

def index(request):
    # Renders the single-page application UI (index.html)
    return render(request, 'index.html')

@csrf_exempt
def generate_project(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            brief = data.get('brief')

            if not brief:
                return JsonResponse({'error': 'Project brief is required.'}, status=400)

            # Call the core AI orchestrator logic
            project_plan_data = generate_project_plan(brief)

            # Returns the structured JSON output directly to the client
            return JsonResponse(project_plan_data, safe=False)

        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON in request body.'}, status=400)
        except ConnectionError as e:
            # Handle API connection or excessive retry failure
            return JsonResponse({'error': str(e)}, status=503)
        except Exception as e:
            # Catch Pydantic validation failures or other internal errors
            return JsonResponse({'error': f'Internal Server Error: {e}'}, status=500)

    return HttpResponse(status=405) # Method Not Allowed