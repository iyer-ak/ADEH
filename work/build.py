from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
D=Document()
S=D.sections[0]
S.page_width=Inches(8.5);S.page_height=Inches(11)
S.left_margin=S.right_margin=S.top_margin=S.bottom_margin=Inches(1)
def xml(el,k,**kw):
 n=OxmlElement('w:'+k)
 for a,v in kw.items():n.set(qn('w:'+a),str(v))
 el.append(n);return n
for st,size in [('Normal',12),('Title',18),('Heading 1',16),('Heading 2',14),('Header',10),('Footer',10),('List Bullet',12)]:
 s=D.styles[st];s.font.name='Times New Roman';s.font.size=Pt(size);s.font.color.rgb=RGBColor.from_string('000000');s.font.bold=st in ['Title','Heading 1','Heading 2']
 for a in list(s.element.rPr.rFonts.attrib):
  if 'theme' in a.lower():del s.element.rPr.rFonts.attrib[a]
 s.paragraph_format.space_before=Pt(11 if st=='Heading 2' else 0);s.paragraph_format.space_after=Pt(6);s.paragraph_format.line_spacing=1.05
 for b in s.element.xpath('./w:pPr/w:pBdr'):b.getparent().remove(b)
h=S.header.paragraphs[0];r=h.add_run('LOCAL DELEGATE     /     INTERNAL ENGINEERING BRIEF');r.bold=True;r.font.color.rgb=RGBColor.from_string('25485F')
f=S.footer.paragraphs[0];f.alignment=WD_ALIGN_PARAGRAPH.CENTER;f.add_run('Version 0.6.0     /     16 December 2026                               ');xml(f._p,'fldSimple',instr='PAGE')
def p(t,lead=''):
 a=D.add_paragraph()
 if lead:a.add_run(lead+' ').bold=True
 a.add_run(t);return a
def sub(t):D.add_heading(t,2)
def page(t):
 a=D.add_heading(t,1);a.paragraph_format.page_break_before=True
def table(headers,rows,widths):
 t=D.add_table(rows=0,cols=len(widths));t.autofit=False
 for col,w in zip(t.columns,widths):col.width=Inches(w)
 b=xml(t._tbl.tblPr,'tblBorders')
 for k in ['top','bottom','left','right','insideH','insideV']:xml(b,k,val='single',sz=5,color='D9D9D9')
 m=xml(t._tbl.tblPr,'tblCellMar')
 for k,v in [('top',55),('bottom',55),('left',100),('right',100)]:xml(m,k,w=v,type='dxa')
 for i,items in enumerate([headers]+rows):
  row=t.add_row();pr=row._tr.get_or_add_trPr();xml(pr,'cantSplit')
  if not i:xml(pr,'tblHeader')
  for j,(c,v) in enumerate(zip(row.cells,items)):
   c.width=Inches(widths[j]);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.TOP
   xml(c._tc.get_or_add_tcPr(),'shd',fill='294B61' if not i else ('F1F5F7' if i%2==0 else 'FFFFFF'))
   a=c.paragraphs[0];a.paragraph_format.space_after=Pt(0);a.paragraph_format.line_spacing=1.0;a.paragraph_format.keep_with_next=not i
   r=a.add_run(v);r.bold=not i or j==0;r.font.size=Pt(11)
   if not i:r.font.color.rgb=RGBColor.from_string('FFFFFF')
def note(t):
 a=p(t);a.paragraph_format.space_before=Pt(7)
 for r in a.runs:r.font.size=Pt(10);r.italic=True
D.add_heading('Local Delegate status and roadmap',0)
p('Keep v0.6.0 in internal testing. The components work in isolation and in simulated sessions. The next release decision depends on a live Android Studio task that moves from Gemini to Ornith, escalates, resumes and finishes after one plan approval.','Recommendation.')
sub('What the product should do')
p('The frontier model turns the user’s goal and design choices into an implementation plan. The selected local model implements it. When progress stalls, the controller asks the frontier for a correction and returns the work to the local model within the approved scope. Cline retains its normal file and command permissions.')
sub('What we have implemented')
table(['Area','Current capability','Evidence and limits'],[
('Local execution','Python CLI, desktop editor and a llama.cpp worker for one selected GGUF model.','Live Windows inference tested with Ornith on Vulkan. No hardware or model inventory.'),
('Evaluation','Optional four-check interview and speed calibration from timed local prompts.','Real evaluation passed three checks. Filtering failed. These probes cannot establish broad coding skill.'),
('Cline integration','Eight MCP tools, a global rule and pre- and post-tool hooks support planning, execution and review.','Tool calls and hook responses tested. Full IDE behavior still needs a live run.'),
('Automatic switching','The native adapter switches modes, monitors generation and limits repair attempts.','Simulated cycles passed on the two supported JetBrains core builds.'),
('Settings','Android Studio panel shows the selected Act model, evaluation results and 25 numeric controls.','Rendered with Cline components. Saved settings and ran evaluation through the handler. Live panel verification is pending.'),
('Distribution','Source ZIP, local history, installation checks, backups and rollback.','Clean extraction and restoration tested. The IDE patches depend on exact versions.')],[1.33,2.62,2.55])
sub('Verification snapshot')
p('All 35 Python tests and the Node adapter checks passed on 16 December. Core file hashes matched installation records for Cline 2.0.9 in Android Studio, PhpStorm and WebStorm and Cline 2.0.1 in PyCharm. Only Android Studio has the integrated settings panel.')
page('How delegation works today')
p('The controller checks progress locally. The frontier sees the conversation when Cline switches to Plan for review. It does not continuously read the local model’s token stream.')
sub('From approval to completion')
table(['Stage','What happens','When work stops or moves on'],[
('1. Plan','The lead records the aim, design, steps, requirements and exact checks through act_plan.','The plan ends with LD-PLAN and its ID. The user approves the completed plan in Cline.'),
('2. Act','The adapter binds the session, model profile and plan. The worker edits and runs checks through Cline.','A new passing check resets the stall and failure counters. Recognized edits invalidate prior passes.'),
('3. Review','A stall, failure loop, deadline or completed turn requests Plan review. The lead checks the diff and evidence.','A successful command is evidence. The lead must still inspect the requested behavior.'),
('4. Resume or close','For an in-scope repair, the lead ends its reply with LD-RETURN and the same plan ID.','The worker rechecks the plan. Missing return instructions, cancellation or the retry cap end automatic handback.')],[1.3,2.65,2.55])
sub('Default policy and editable limits')
table(['Decision','Default behavior'],[
('Speed calibration','Use the full 245-second deadline until prompt and output rates are available. Allow 40 seconds for startup separately.'),
('Turn allowance','Estimate prompt and output time from median rates. Double the estimate, add 12 seconds and constrain it to 30–245 seconds.'),
('Progress limits','Use the larger of 180 seconds or two turn allowances for stalls, and 600 seconds or four allowances for total active time. Review after 25 tool calls.'),
('Failure and repetition','Review after three tool failures since progress or three repeats of a sequence of one to three tool calls. These limits are independent.'),
('Repair limits','Allow up to three automatic returns to Act. Approval expires after 24 hours. A return limit does not cap spending.'),
('Learning','Require two of four interview checks when evaluated. For each category, use (passes + 1) / (trials + 2) over the latest 20 grades. Below 50% after three trials, route to the lead for 24 hours.')],[1.58,4.92])
note('A 120-second turn allowance gives a 240-second stall window and a 600-second active budget. The controller estimates active time from gaps between tools. It excludes tool runtime and caps long gaps.')
page('Work required before wider use')
p('The following priorities are proposed. P0 covers the checks needed to trust automatic execution. P1 covers the work needed to share a repeatable build with other users.')
sub('P0  Verify the integrated workflow')
table(['Test','Acceptance criteria'],[
('Live settings','Restart Android Studio. Open Cline Settings, then Local Delegate. Confirm the model matches Act. Change one limit, save, reopen and restore it. Run the evaluation and verify all four results.'),
('One approval','Use a disposable project with a known failing test. Approve one Gemini plan, observe Ornith edit the file, then verify that Plan reviews the resulting diff and test output.'),
('Forced escalation','Trigger a controlled repeated failure. Confirm a single Plan review, an in-scope correction, a return to the same task and a passing check without a second plan approval.'),
('Stop conditions','Test a stalled generation, user cancellation, a queued prompt, a changed model and an exhausted return limit. Confirm no automatic restart after cancellation or switch into another task.'),
('Verification accuracy','Run passing and failing checks through actual Android Studio terminal wrappers. Verify that missing or ambiguous exit markers remain unverified and that edits invalidate earlier results.')],[1.58,4.92])
sub('P1  Make the pilot reliable and shareable')
p('Detect missing hooks, stale plan IDs, model mismatches, port conflicts and unsupported Cline versions before execution. Offer a clear manual path. Verify the Act server survives switching and releases memory on shutdown.','Startup and recovery.')
p('Add a per-task frontier budget and visible stop reason. Document what reaches the provider. Review unauthenticated loopback access and the retention of briefs and command text. Provide a way to clear history.','Cost and privacy.')
p('Connect native Act review outcomes and timed model calls to the appropriate learning profiles. The existing candidate grading path does not establish that every native task trains the router. Keep infrastructure errors separate from incorrect results.','Learning coverage.')
p('Test installation, upgrade and rollback on a second Windows machine. Restore the settings tab before restoring the core. Select a distribution license and check notices before publishing. Keep credentials, history, model weights and patched Cline binaries out of releases.','Release packaging.')
page('Optional capabilities and evaluation plan')
p('These proposals aim to improve completion rates, reduce waiting or lower frontier costs.')
sub('What we could implement next')
table(['Opportunity','What to build','How to judge it'],[
('Better interview','Add graded debugging, testing, instruction-following and context tasks. Vary difficulty for the selected model.','Compare predictions with later task outcomes. Check whether a longer interview improves routing.'),
('Earlier stall detection','Track progress velocity and evaluate cumulative sum detection for sustained slowdowns. Add repeated-text checks for generation loops.','Measure earlier detection against false alarms on slow but successful jobs.'),
('Smarter timeouts','Estimate completion probability from elapsed time and progress. Treat interrupted runs as incomplete observations.','Compare against the current hardware-adjusted timeout on held-out tasks.'),
('Cost-aware routing','Estimate the cost of waiting versus escalating. Later, test contextual bandits to choose local execution or frontier help.','Adopt only if cost or latency improves at comparable verified quality.'),
('Frontier repair','Let the frontier implement a bounded difficult portion under explicit permissions, then return the remaining work.','Verify one writer at a time, preservation of local changes and no scope expansion.'),
('Reporting and reach','Add a task timeline, costs and escalation reasons. Consider explicitly configured Ollama, LM Studio and Linux or macOS support.','Require real runtime tests for each supported combination. Keep automatic discovery out of scope.')],[1.38,2.72,2.4])
sub('Benchmark before changing policy')
p('Run the same tasks from identical starting revisions in four configurations. Compare local only, frontier only, a fixed timeout and the current adaptive policy. Use independent acceptance tests and include slow successful cases, genuine loops and unavailable runtimes.')
p('Record verified success, regressions, cost per verified completion, median and 95th-percentile duration, unnecessary escalations and manual interventions. Establish a baseline before setting release targets. No savings claim is supported yet.')
note('This assessment draws on v0.6.0 source code, settings, installation records, Python and Node tests, local evaluation results and simulated sessions.')
D.core_properties.title='Local Delegate status and roadmap'
D.core_properties.author='Local Delegate engineering'
D.save('outputs/Local-Delegate-Status-and-Roadmap.docx')


