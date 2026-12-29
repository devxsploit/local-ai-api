import subprocess
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

def run(cmd):
    output = subprocess.check_output(["bash","-eo","pipefail","-c",cmd],text=True).strip()
    print(cmd,output,flush=True)
    return output

base="http://127.0.0.1:8000"
Path("screenshots").mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    page=browser.new_page(viewport={"width":1360,"height":720},device_scale_factor=1.25)
    def proof(name,*commands):
        page.set_content("""<style>body{margin:0;background:#101923;color:#ecf3fa;font:19px/1.5 monospace;padding:32px}pre{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere;margin:0 0 20px}b{color:#79dfc3}</style>""")
        for cmd,out in commands:
            page.evaluate("""([cmd,out])=>{const b=document.createElement('b'),pre=document.createElement('pre');b.textContent='$ '+cmd;pre.textContent=out;document.body.append(b,pre)}""",[cmd,out])
        page.screenshot(path="screenshots/"+name+".png",full_page=True)
    def execute(cmd):
        return cmd,run(cmd)
    direct="""curl -fsS http://127.0.0.1:11434/api/generate -d '{"model":"llama3.2:1b","prompt":"What is an API? One sentence.","stream":false}' | jq '{model,response,done}'"""
    proof("01-ollama",execute("ollama list"),execute(direct))
    def asset(route):
        route.fulfill(path=Path("/tmp/ui/node_modules/swagger-ui-dist")/route.request.url.split("/")[-1])
    page.route("**/swagger-ui-bundle.js",asset)
    page.route("**/swagger-ui.css",asset)
    page.goto(base+"/docs",wait_until="domcontentloaded")
    page.locator(".opblock").nth(7).wait_for()
    page.locator(".opblock").filter(has_text="/health").first.locator(".opblock-summary").click()
    page.get_by_text("Try it out",exact=True).click()
    page.get_by_text("Execute",exact=True).click()
    page.locator(".live-responses-table").wait_for()
    page.wait_for_timeout(900)
    page.screenshot(path="screenshots/02-swagger.png",full_page=True)
    ask="""curl -fsS http://127.0.0.1:8000/ai/ask -H 'Content-Type: application/json' -d '{"question":"What is SQLite? Give a one-sentence definition."}' | jq"""
    result=execute(ask)
    old=execute("systemctl show local-ai-api -p MainPID")
    run("sudo systemctl kill --kill-whom=main -s SIGKILL local-ai-api")
    run("sleep 5; curl -fsS --retry 20 --retry-connrefused http://127.0.0.1:8000/health")
    new=execute("systemctl show local-ai-api -p MainPID")
    assert old!=new
    records=execute("curl -fsS http://127.0.0.1:8000/ai/history | jq")
    assert json.loads(result[1]) in json.loads(records[1])
    proof("03-history",result,records)
    proof("04-recovery",old,("sudo systemctl kill --kill-whom=main -s SIGKILL local-ai-api",""),new,execute("systemctl is-enabled local-ai-api"),execute("systemctl status local-ai-api --no-pager"),execute("systemctl is-active ollama"))
    proof("05-journal",execute("sudo journalctl -u local-ai-api -n 24 --no-pager -o short-iso"))
    browser.close()
