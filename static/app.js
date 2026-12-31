const admin=account.role==='admin',faculty=account.role==='faculty'
const key=account.id+':'+(account.generation?account.generation+':':'')
function safe(text){const node=document.createElement('span');node.textContent=text;return node.innerHTML.replaceAll('&quot;', '&amp;quot;').replaceAll(String.fromCharCode(34),'&quot;')}
const pages=['Dashboard','Browse books','Syllabus','Saved books','History']
const icons=['layout-dashboard','library-big','file-text','bookmark','history']
const icon=name=>'<i data-lucide="'+name+'"></i>'
const dialog=document.querySelector('dialog')
let books=[],page=0,results=[],saved=JSON.parse(localStorage[key+'saved']||'[]'),recent=JSON.parse(localStorage[key+'recent']||'[]')
let ledger={records:[],members:[]},filterLoans='Issued'
pages.push(admin?'Circulation':'My loans')
icons.push('book-open-check')
if(faculty)pages[3]='Reading list'
if(admin){pages[1]='Manage books';pages[2]='Members';icons[2]='users';pages.push('Reports');icons.push('chart-column')}
document.querySelector('nav').innerHTML=pages.map((p,i)=>`<button onclick="go(${i})">${icon(icons[i])}${p}</button>`).join('')
function go(i){
 if(admin&&i===6)loadReport()
 if(admin&&i===2)loadMembers()
 if(i===2&&!admin&&!results.length)return upload()
 notice='';offset=0;page=i;q.value='';render();scrollTo(0,0)
}
function toggle(id){
 saved=saved.includes(id)?saved.filter(x=>x!==id):[...saved,id]
 localStorage[key+'saved']=JSON.stringify(saved);render()
}
function grid(list){
 return list.length?`<div class=grid>${list.map(b=>`
 <div class=card><button class=book onclick="detail('${b.isbn}')">
 <div class=cover>${cover(b)}</div>
 <h3>${safe(b.title)}</h3><em>${safe(b.author)}</em>
 <span class="status ${b.free?'':'out'}">${availability(b)}</span>
 ${b.hits?'<span class=hits>Matched · '+safe(b.hits.join(', '))+'</span>':''}</button>
 <button aria-label="Save ${safe(b.title)}" aria-pressed="${saved.includes(b.isbn)}" class="save ${saved.includes(b.isbn)?'saved':''}" onclick="toggle('${b.isbn}')">${icon('bookmark')}</button></div>`).join('')}</div>`:'<p>No matching books. Try a different topic or search term.</p>'
}
function render(){
 document.querySelectorAll('nav button').forEach((el,i)=>el.classList.toggle('active',page===i))
 let html='<h1>'+pages[page]+'</h1>'
 if(page===0)html=`<h1>${faculty?'Faculty dashboard':'Welcome back, '+safe(account.name.split(' ')[0])+'!'}</h1><p>${faculty?'Plan your courses and save books to your reading list.':'Find the right books for your courses and explore the library.'}</p>
 <div class=hero><h2>${faculty?'Build a course reading list':'Syllabus recommendations'}</h2><p>Upload your syllabus to discover books matched to each unit and topic in your course.</p><button class=primary onclick="upload()">${icon('upload')} Upload syllabus</button></div>
 <div class=row><h2>${results.length?"Recommended for you":"Computer science picks"}</h2><button onclick="go(${results.length?2:1})">View all ${icon('arrow-right')}</button></div>`+grid(results.length?[...new Map(results.flatMap(r=>r.books).map(b=>[b.isbn,b])).values()].slice(0,4):books.slice(0,4))
 if(page===1){
 const list=books.filter(b=>matchesFilters(b)&&q.value.trim().toLowerCase().split(/\s+/).every(w=>[b.title,b.author,b.subject,b.isbn,b.topics,...(b.contents||[])].join(' ').toLowerCase().includes(w)))
 if(admin)html=management(list);else {
 if(offset>=list.length)offset=0
 html+=filterPanel()+`<p>${list.length.toLocaleString('en-US')} ${list.length===1?'title':'titles'} · Search titles, authors, topics and chapter headings.</p>
 <div class=toolbar><span>${list.length?offset+1:0}–${Math.min(offset+20,list.length)} of ${list.length}</span><div class=actions>${paging(list)}</div></div>`+grid(list.slice(offset,offset+20))+'<div class=row>'+paging(list)+'</div>'
 }
 }
 if(faculty&&page===0)html+='<div class=row><h2>Course reading list</h2></div>'+(saved.length?grid(books.filter(b=>saved.includes(b.isbn))):'<p>Bookmark a book to add it to your list.</p>')
 if(admin&&(page===0||page===2)){
 const directory=document.querySelector('#directory').content
 const members=directory.childElementCount
 const free=books.reduce((n,b)=>n+b.free,0),total=books.reduce((n,b)=>n+b.total,0)
 html=page===0?`<h1>Admin dashboard</h1><div class=toolbar><p>Library overview</p><button class=primary onclick="go(1)">Manage books →</button></div><div class=grid>${[['Book titles',books.length],['Available copies',free],['Issued copies',total-free],['Members',members]].map(([name,n])=>`<div class=stats>${name}<h2>${n}</h2></div>`).join('')}</div><div class=row><h2>Recent registrations</h2><button onclick="go(2)">All members →</button></div>`:'<h1>Members</h1>'
 html=page===0?html.replace('<div class=row><h2>Recent registrations','<div id=requests></div><div class=row><h2>Recent registrations'):html+'<div id=requests></div>'
 if(page===2)html='<h1>Member management</h1><div id=requests></div>'+memberPanel()
 else html+=Array.from(directory.children).slice(0,5).map(x=>x.outerHTML).join('')
 }
 if(page===2&&!admin)html=syllabusPage()
 if(page===3)html+='<p>Bookmarks saved on this device.</p>'+(saved.length?grid(books.filter(b=>saved.includes(b.isbn))):'<button class=primary onclick="go(1)">Browse books</button>')
 if(page===0||page===4)html+='<div class=row><h2>Recent searches</h2></div>'+(recent.length?recent.map((x,i)=>`<button class=history onclick="searchAgain(${i})">${icon('history')}<span></span></button>`).join(''):'<p>Your searches will appear here.</p>')
 if(page===5)html=loanView()
 if(admin&&page===6)html=reportPanel()
 if(page===0){
 const marker=admin?'<div class=row><h2>Recent registrations':'<div class=row><h2>'
 html=html.replace(marker,loanSummary()+marker)
 }
 content.innerHTML=html
 if(admin)drawRequests()
 if(admin&&page===2)drawMembers()
 document.querySelectorAll('.history span').forEach((s,i)=>s.textContent=recent[i])
 lucide.createIcons()
}
function searchAgain(i){q.value=recent[i];page=1;render();scrollTo(0,0)}
q.oninput=()=>{offset=0;page=1;render()}
q.onchange=()=>{
 if(q.value.trim()){recent=[...new Set([q.value.trim(),...recent])].slice(0,8);localStorage[key+'recent']=JSON.stringify(recent)}
}
document.onkeydown=e=>{if(e.key==='/'&&!dialog.open&&document.activeElement!==q){e.preventDefault();q.focus()}}
function modal(html){dialog.querySelector('article').innerHTML=html;dialog.showModal()}
function profile(){modal(`<h2>${safe(account.name)}</h2><p>${safe(account.id)} · ${account.role}<br>${safe(account.department)}</p><form method=post action="/logout"><input type=hidden name=csrf value="${csrf}"><button class=primary>Sign out</button></form>`)}
function info(){modal('<h2>Library help</h2><p>Search by title, ISBN, author or topic. Bookmark titles to save them on this device. Select your profile to sign out.</p>')}
function detail(id){
 const b=books.find(x=>x.isbn===id)
 modal(`${cover(b)}<h2>${safe(b.title)}</h2><p>${safe(b.author)}<br>${safe(b.publisher)} · ${imprint(b)}<br>ISBN ${id}</p>${safe(b.topics)}${b.lccn?`<details><summary>Selected contents</summary><ul>${b.contents.map(t=>'<li>'+safe(t)+'</li>').join('')}</ul><a href="https://lccn.loc.gov/${b.lccn}" target="_blank" rel="noopener">Library of Congress record ↗</a></details>`:''}<p>${b.total?b.free+' available · '+(b.total-b.free)+' issued · '+b.total+' total':'No local copies recorded'}</p><button class=primary onclick="toggle('${id}');dialog.close()">${saved.includes(id)?'Remove from saved':'Save book'}</button>`)
}
function upload(){
 modal(`<h2>Upload syllabus</h2><p>Choose a text-based PDF, DOCX or TXT file up to 5 MB, or paste your topics below. Start each unit on a new line with “Unit I” or “Unit 2”.</p><details><summary>How does matching work?</summary><p>Folio extracts text and splits it by unit. A local AI model compares each topic with book titles, subjects and selected contents. Results include estimated match scores and recorded availability. Scanned images need text recognition first.</p></details><form><input type=file aria-label="Syllabus file" name=file accept=".pdf,.docx,.txt"><textarea rows=5 name=text aria-label="Syllabus text" placeholder="Unit I: Sorting, Data Structures&#10;Unit II: Machine Learning"></textarea><button class=primary>Find books</button><button type=button class=sample onclick="sampleTopics(this.form)">Try a sample syllabus</button><p role=alert></p></form>`)
 dialog.querySelector('form').onsubmit=async e=>{
 e.preventDefault();const form=e.target
 form.querySelector('button').disabled=true
 form.querySelector('p').textContent='Analyzing units and matching catalog topics…'
 try{
 const body=new FormData(form);body.append('csrf',csrf);const res=await fetch('/match',{method:'POST',body})
 if(!res.ok){form.querySelector('p').textContent=res.status===400?await res.text():'Check your file size and sign-in.';return}
 results=await res.json();activeUnit=0;dialog.close();go(2)
 }catch{form.querySelector('p').textContent='Enter topics or select a readable syllabus under 5 MB.'}
 finally{form.querySelector('button').disabled=false}
 }
}
refreshLibrary().then(render).catch(()=>content.textContent='Catalog unavailable. Reload to try again.')

window.onpageshow=e=>{if(e.persisted)location.reload()}

let offset=0, notice=''
function availability(b){return b.total?b.free+' of '+b.total+' available':'No local copies'}
function imprint(b){return b.year?safe(b.edition):safe(b.edition)+' edition'}
function cover(b){
 if(b.lccn)return `<div class="printCover c${Number(b.isbn.slice(-2))%5}"><span>${safe(b.subject.slice(0,38))}</span><div>${safe(b.title.slice(0,68))}</div><span>${safe(b.year)}</span></div>`
 return `<img loading="lazy" src="/static/${b.isbn}.jpg" alt="" onerror="this.onerror=null;this.src='/static/book.svg'">`
}
function paging(list){
 return `${offset?'<button class=outline onclick="offset-=20;render();scrollTo(0,0)">← Previous</button>':''}${list.length>offset+20?'<button class=outline onclick="offset+=20;render();scrollTo(0,0)">Next →</button>':''}`
}
function management(list){
 if(offset>=list.length)offset=0
 return `<div class=toolbar><h1>Manage books</h1><div class=actions>
 <button class=outline onclick="importBooks()">${icon('upload')} Import books</button>
 <button class=primary onclick="editor()">${icon('plus')} Add book</button></div></div>
 ${filterPanel()}<p role=status>${safe(notice)||list.length+' titles · '+list.reduce((n,b)=>n+b.total,0)+' copies'}</p>
 <div class=inventory><div class="entry heading"><span>Book</span><span>Subject</span><span>Availability</span><span>Actions</span></div>
 ${list.slice(offset,offset+20).map(b=>`<div class=entry>
 <button class=title onclick="detail('${b.isbn}')">${cover(b)}<span>${safe(b.title)}<em>${safe(b.author)}</em><em>ISBN ${b.isbn}</em></span></button>
 <span class=subject>${safe(b.subject)}</span>
 <span class="status ${b.free?'':'out'}">${availability(b)}</span>
 <div class=actions><button class=outline onclick="copies('${b.isbn}')">Copies</button>
 <button aria-label="Edit book" title="Edit book" onclick="editor('${b.isbn}')">${icon('pencil')}</button>
 <button class=danger aria-label="Delete book" title="Delete book" onclick="removeTitle('${b.isbn}')">${icon('trash-2')}</button></div></div>`).join('')||'<p>No books found.</p>'}</div>
 <div class=row>${offset?'<button onclick="offset-=20;render();scrollTo(0,0)">← Previous</button>':''}${list.length>offset+20?'<button onclick="offset+=20;render();scrollTo(0,0)">Next →</button>':''}</div>`
}
function bookBy(id){return books.find(b=>b.isbn===id)}
function formBox(title,fields,action,id,label){
 modal(`<h2>${title}</h2><form class=edit>${fields}<p role=alert></p><div class=actions><button type=button onclick="dialog.close()">Cancel</button><button class="primary ${action==='delete'?'red':''}">${label}</button></div></form>`)
 dialog.querySelector('form').onsubmit=e=>{e.preventDefault();changeBook(action,id,new FormData(e.target))}
}
function editor(id=''){
 const b=bookBy(id)||{}
 const fields=['title','author','isbn','publisher','edition','subject','topics']
 formBox(id?'Edit book':'Add book',fields.map(k=>`<label>${k==='isbn'?'ISBN':k==='topics'?'Topics, separated by commas':k==='edition'&&b.year?'Publication year':k[0].toUpperCase()+k.slice(1)}<input name="${k}" value="${safe(b[k]||'')}" maxlength=500 required></label>`).join('')+(id?'':'<div class=actions><label>Total copies<input name=copies type=number min=1 max=500 value=1 required></label><label>Available<input name=available type=number min=0 max=500 value=1 required></label></div>'),id?'edit':'add',id,id?'Save changes':'Add book')
}
function removeTitle(id){
 const b=bookBy(id)
 formBox('Delete book?',`<p>This permanently deletes <strong style="display:inline;font:inherit;font-weight:bold;margin:0;letter-spacing:0">${safe(b.title)}</strong> and all ${b.total} copies, including ${b.total-b.free} issued. This cannot be undone.</p>`,'delete',id,'Delete book')
}
function importBooks(){
 formBox('Import books',`<p>Upload a UTF-8 CSV or the first sheet of an Excel workbook (.xlsx). Use one row per ISBN, up to 10,000 titles. Duplicate or invalid rows cancel the entire import.</p><a href="/static/books.csv" download>Download CSV template ↓</a><label>Catalog file<input type=file name=file accept=".csv,.xlsx" required></label>`,'import','','Import books')
}
async function copies(id){
 const b=bookBy(id)
 const res=await fetch('/admin/catalog?id='+id)
 if(!res.ok||res.redirected)return location.reload()
 const rows=await res.json()
 formBox('Manage copies',`<p>${safe(b.title)} · ${b.free} available</p>
 <div class=copylist>${rows.map(c=>`<div class=member>Copy #${c.number}<span>${c.available?'Available':currentLoan(id,c.number)?'Issued':'Unassigned'}</span>
 <button type=button onclick="copyAction('${c.available?'issue':'return'}','${id}',${c.number})">${c.available?'Issue':'Return'}</button>
 ${c.available&&rows.length>1?`<button type=button class=danger aria-label="Remove copy ${c.number}" onclick="copyAction('remove','${id}',${c.number})">Remove</button>`:'<span></span>'}</div>`).join('')}</div>
 <label>New available copies<input type=number min=1 max=500 required name=count value=1></label>`,'more',id,'Add copies')
 dialog.querySelector('.edit button[onclick="dialog.close()"]').textContent='Done'
}
function copyAction(action,id,n){
 if(action==='issue')return issue(id,n)
 if(action==='return')return acceptReturn(id,n)
 if(action==='remove'&&!confirm('Remove copy #'+n+'?'))return
 const body=new FormData();body.set('number',n);changeBook(action,id,body)
}
async function changeBook(action,id,body){
 for(const [key,value] of Object.entries({csrf,action,id}))body.set(key,value)
 const form=dialog.querySelector('form')
 form.querySelectorAll('button').forEach(x=>x.disabled=true)
 try{
 if(action==='issue')body.set('id',body.get('titleId'))
 const res=await fetch('/admin/catalog',{method:'POST',body})
 if(res.redirected)return location.reload()
 if(res.status===413)throw Error('Choose a file under 6 MB.')
 const data=await res.json()
 if(!res.ok)throw Error(data.error)
 await refreshLibrary()
 if(action==='issue')filterLoans='Issued'
 notice=data.message
 render()
 if(['more','remove'].includes(action))await copies(id)
 else dialog.close()
 }catch(e){form.querySelector('[role=alert]').textContent=e.message}
 finally{form.querySelectorAll('button').forEach(x=>x.disabled=false)}
}

async function refreshLibrary(){
 const [titles,loans]=await Promise.all(['/books','/loans'].map(async url=>{
   const r=await fetch(url)
   if(r.redirected||r.status===401)location.replace('/')
   if(!r.ok)throw Error('Unable to refresh library.')
   return r.json()
 }))
 books=titles;ledger=loans
}
const currentLoan=(id,n)=>ledger.records.find(l=>!l.returned&&l.isbn===id&&l.number===n)
const late=l=>!l.returned&&l.due<ledger.today
const formatDay=d=>new Date(d+'T12:00:00').toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'})
function showLoans(tab){filterLoans=tab;go(5)}
function loanSummary(){
 const active=ledger.records.filter(l=>!l.returned)
 const overdue=active.filter(late).length
 return `<div class="loanSummary toolbar"><div><h2>${admin?'Circulation':'Issued books'}</h2>
 <p>${active.length} active · <span class="${overdue?'danger':''}">${overdue} overdue</span>${active.length&&!admin?' · '+safe(active[0].title)+' due '+formatDay(active[0].due):''}</p></div>
 <div class=actions><button onclick="showLoans('History')">Borrowing history</button>
 ${admin?'<button class=primary onclick="issue()">Issue book</button>':'<button class=outline onclick="showLoans(\'Issued\')">View loans</button>'}</div></div>`
}
function loanView(){
 const records=ledger.records.filter(l=>filterLoans==='History'?l.returned:filterLoans==='Overdue'?late(l):!l.returned)
 const unassigned=books.reduce((n,b)=>n+b.total-b.free,0)-ledger.records.filter(l=>!l.returned).length
 return `<div class=toolbar><h1>${admin?'Circulation':'My loans'}</h1>${admin?'<button class=primary onclick="issue()">+ Issue book</button>':''}</div>
 <p>${safe(notice)||'Active loans are sorted by due date.'}</p>
 <div class="actions tabs">${['Issued','Overdue','History'].map(t=>`<button class="${t===filterLoans?'primary':'outline'}" onclick="showLoans('${t}')">${t}</button>`).join('')}</div>
 <div class=inventory>${records.map(l=>`<div class=loanrow>
 <div>${safe(l.title)}<em>Copy #${l.number} · ${l.isbn}</em></div>
 ${admin?`<div>${safe(l.name)}<em>${l.role} · ${safe(l.borrower)}</em></div>`:''}
 <div class="${late(l)?'danger':''}">${late(l)?'Overdue · ':''}Due ${formatDay(l.due)}<em>Issued ${formatDay(l.issued)}</em></div>
 ${l.returned?'Returned '+formatDay(l.returned):admin?`<button class=outline onclick="acceptReturn('${l.isbn}',${l.number})">Return</button>`:''}</div>`).join('')||'<div class=loanrow>'+({Issued:'No active loans.',Overdue:'No overdue books.',History:'No returned books yet.'})[filterLoans]+'</div>'}</div>
 ${admin&&unassigned?'<p>'+unassigned+' copies have no borrower on record. Use Manage books → Copies to return them.</p>':''}`
}
async function issue(id='',number=0){
 await refreshLibrary()
 const choices=books.filter(b=>b.free)
 if(!choices.length||!ledger.members.length)return modal('<p>A registered borrower and an available copy are required.</p>')
 formBox('Issue book',`<label>Find a title or ISBN<input type=search placeholder="Filter available books" oninput="filterChoices(this.value)"></label><label>Book<select name=titleId required onchange="loadCopies()">${choices.map(b=>`<option value="${b.isbn}" ${id===b.isbn?'selected':''}>${safe(b.title)} · ${b.isbn}</option>`).join('')}</select></label>
 <label>Available copy<select name=number required></select></label>
 <label>Borrower<select name=borrower required><option value="">Select student or faculty</option>${ledger.members.map((m,i)=>`<option value="${safe(m.id)}">${safe(m.name)} · ${safe(m.id)} (${m.role})</option>`).join('')}</select></label>
 <label>Due date<input type=date name=due required min="${ledger.today}" value="${ledger.defaultDue}"></label>`,'issue',id,'Issue book')
 await loadCopies(number)
}
async function loadCopies(number=0){
 const select=dialog.querySelector('[name=number]')
 const book=dialog.querySelector('[name=titleId]')
 const id=book.value
 select.innerHTML='<option value="">Loading…</option>'
 const copies=await (await fetch('/admin/catalog?id='+id)).json()
 if(book.value!==id)return
 select.innerHTML=copies.filter(c=>c.available).map(c=>`<option value="${c.number}" ${number===c.number?'selected':''}>Copy #${c.number}</option>`).join('')||'<option value="">No available copies</option>'
}
function acceptReturn(id,n){
 const l=currentLoan(id,n)
 formBox('Return book',`<p>${safe(bookBy(id).title)} · Copy #${n}</p><p>${l?safe(l.name)+' · '+safe(l.borrower)+'<br>Due '+formatDay(l.due):'No borrower recorded. This will make the copy available.'}</p>
 <input type=hidden name=number value="${n}"><input type=hidden name=loan value="${l?.id||''}">`,'return',id,'Confirm return')
}
window.addEventListener('focus',async()=>{
 if(dialog.open)return
 if(admin&&page===6)return loadReport()
 if(admin&&page===2)return loadMembers()
 await refreshLibrary()
 if(dialog.open)return
 const form=document.querySelector('.filters')
 const draft=form?new FormData(form):null
 render()
 if(draft)for(const [key,value] of draft)document.querySelector('.filters').elements[key].value=value
})

let activeUnit=0
async function sampleTopics(form){
 form.reset()
 form.elements.text.value=await (await fetch('/static/sample-syllabus.txt')).text()
 form.requestSubmit()
}
function syllabusPage(){
 const unit=results[activeUnit]
 const matches=unit.books.filter(b=>bookBy(b.isbn))
 return `<div class=toolbar><h1>Syllabus matches</h1><button class=primary onclick="upload()">${icon('upload')} New syllabus</button></div>
 <p>Compared with ${books.length.toLocaleString('en-US')} titles using topic similarity, unit coverage and chapter matches. A high score doesn’t guarantee full coverage.</p>
 <div class="actions tabs units">${results.map((r,i)=>`<button class="${activeUnit===i?'primary':'outline'}" aria-pressed="${activeUnit===i}" onclick="activeUnit=${i};render()">${safe(r.unit)}</button>`).join('')}</div>
 <div class=unitInfo><strong>${icon('sparkles')} ${safe(unit.unit)}</strong>${safe(unit.topics.join(' · '))}</div>
 <div class=row><h2>Recommended books</h2><em>${matches.length} matches</em></div>
 ${matches.map(r=>{
 const b=bookBy(r.isbn)
 return `<div class=recommend>
 <button class=thumb onclick="detail('${b.isbn}')" aria-label="View book details">${cover(b)}</button>
 <div class=explain><button onclick="detail('${b.isbn}')">${safe(b.title)}</button>
 <em>${safe(b.author)} · ${imprint(b)}</em>
 <div class=chips>${r.hits.map(h=>`<span>${safe(h)}</span>`).join('')}</div>
 <div class=refs>${b.lccn?"Related contents":"Relevant chapters"}</div>${r.chapters.length?r.chapters.map(c=>`<div class=reference>${safe(c)}</div>`).join(''):'<em>No chapter references cataloged for this match.</em>'}</div>
 <div class=metrics><div class=percent>${r.score}% match</div><progress value="${r.score}" max=100></progress>
 <span class="status ${b.free?'':'out'}">${availability(b)}</span>
 <button class=outline onclick="detail('${b.isbn}')">View details →</button></div></div>`
 }).join('')||'<p>No close matches in the current catalog. Try more specific topics.</p>'}`
}

let pendingFaculty=[],filters={}
async function updateRequests(){
 if(!admin||document.hidden)return
 const r=await fetch('/admin/requests')
 if(r.redirected)return location.replace('/')
 if(!r.ok)return
 const data=await r.json()
 if(JSON.stringify(data)!==JSON.stringify(pendingFaculty)){
  pendingFaculty=data
  drawRequests()
 }
}
function drawRequests(){
 const target=document.getElementById('requests')
 if(!target)return
 target.innerHTML=`<div class="row"><h2>Faculty requests</h2><span class=badge>${pendingFaculty.length} pending</span></div>
 ${pendingFaculty.map(m=>`<form method=post action="/admin/requests" class="review toolbar">
 <input type=hidden name=csrf value="${csrf}"><input type=hidden name=request_id value="${m.request_id}">
 <div>${safe(m.name)} · ${safe(m.id)}<em>${safe(m.department)} · Requested ${safe(m.submitted.slice(0,10))}</em></div>
 <div class=actions><button class="outline danger" name=decision value=reject onclick="return confirm('Decline this request? The applicant can reapply.')">Decline</button>
 <button class=primary name=decision value=approve>Approve</button></div></form>`).join('')||'<p>No faculty requests awaiting review.</p>'}`
}
if(admin){
 updateRequests()
 setInterval(() => { if (!document.hidden) updateRequests() },60000)
 window.addEventListener('focus',updateRequests)
}
function matchesFilters(b){
 return (!filters.subject||b.subject.toLowerCase().includes(filters.subject.toLowerCase()))&&
 (!filters.author||b.author.toLowerCase().includes(filters.author.toLowerCase()))&&
 (!filters.category||b.category===filters.category)&&
 (!filters.stock||(filters.stock==='Available'?b.free>0:b.free===0))
}
function filterPanel(){
 const select=(k,name,options)=>`<label>${name}<select name="${k}"><option value="">All</option>${options.map(v=>`<option ${filters[k]===v?'selected':''}>${safe(v)}</option>`).join('')}</select></label>`
 return `<form class=filters onsubmit="event.preventDefault();applyFilters(this)">
 <div class=toolbar><h3>Search filters</h3><button type=button onclick="q.value='';applyFilters()">Clear all</button></div>
 <div class=criteria>
 ${['subject','author'].map(k=>`<label>${k==='author'?'Author':'Subject'}<input type=text name="${k}" value="${safe(filters[k]||'')}" placeholder="${k==='author'?'Name or surname':'Any subject'}" list="${k}Options" oninput="suggestValues(this)" autocomplete=off><datalist id="${k}Options"></datalist></label>`).join('')}
 ${select('category','Category',[...new Set(books.map(b=>b.category))].sort())}
 ${select('stock','Availability',['Available','Unavailable'])}
 <button class=primary>Apply filters</button></div></form>`
}
function suggestValues(input){
 const terms=new Set(),term=input.value.trim().toLowerCase()
 for(const b of books){
  const v=b[input.name]
  if(v.toLowerCase().includes(term))terms.add(v)
  if(terms.size===15)break
 }
 input.list.innerHTML=[...terms].map(v=>`<option value="${safe(v)}"></option>`).join('')
}
function applyFilters(form){
 filters=form?Object.fromEntries(new FormData(form)):{}
 for(const key of Object.keys(filters))filters[key]=filters[key].trim()
 offset=0;notice='';render()
}
function filterChoices(text){
 const select=dialog.querySelector('[name=titleId]')
 select.innerHTML=books.filter(b=>b.free&&(b.title+' '+b.isbn).toLowerCase().includes(text.toLowerCase())).map(b=>`<option value="${b.isbn}">${safe(b.title)} · ${b.isbn}</option>`).join('')||'<option value="">No matching books</option>'
 loadCopies()
}
