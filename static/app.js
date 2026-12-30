const admin=account.role==='admin',faculty=account.role==='faculty'
const key=account.id+':'
function safe(text){const node=document.createElement('span');node.textContent=text;return node.innerHTML}
const pages=['Dashboard','Browse books','Syllabus','Saved books','History']
const icons=['layout-dashboard','library-big','file-text','bookmark','history']
const icon=name=>'<i data-lucide="'+name+'"></i>'
const dialog=document.querySelector('dialog')
let books=[],page=0,results=[],saved=JSON.parse(localStorage[key+'saved']||'[]'),recent=JSON.parse(localStorage[key+'recent']||'[]')
if(faculty)pages[3]='Reading list'
if(admin){pages[2]='Members';icons[2]='users'}
document.querySelector('nav').innerHTML=pages.map((p,i)=>`<button onclick="go(${i})">${icon(icons[i])}${p}</button>`).join('')
function go(i){
 if(i===2&&!admin&&!results.length)return upload()
 page=i;q.value='';render();scrollTo(0,0)
}
function toggle(id){
 saved=saved.includes(id)?saved.filter(x=>x!==id):[...saved,id]
 localStorage[key+'saved']=JSON.stringify(saved);render()
}
function grid(list){
 return list.length?`<div class=grid>${list.map(b=>`
 <div class=card><button class=book onclick="detail('${b.isbn}')">
 <div class=cover><img src="/static/${b.isbn}.jpg" alt=""></div>
 <h3>${b.title}</h3><em>${b.author}</em>
 <span class="status ${b.free?'':'out'}">${b.free?b.free+' of '+b.total+' available':'All copies issued'}</span>
 ${b.hits?'<span class=hits>Matched · '+b.hits.join(', ')+'</span>':''}</button>
 <button aria-label="Save ${b.title}" aria-pressed="${saved.includes(b.isbn)}" class="save ${saved.includes(b.isbn)?'saved':''}" onclick="toggle('${b.isbn}')">${icon('bookmark')}</button></div>`).join('')}</div>`:'<p>No matching books. Try a different topic or search term.</p>'
}
function render(){
 document.querySelectorAll('nav button').forEach((el,i)=>el.classList.toggle('active',page===i))
 let html='<h1>'+pages[page]+'</h1>'
 if(page===0)html=`<h1>${faculty?'Faculty dashboard':'Welcome back, '+safe(account.name.split(' ')[0])+'!'}</h1><p>${faculty?'Plan your courses and save books to your reading list.':'Find the right books for your courses and explore the library.'}</p>
 <div class=hero><h2>${faculty?'Build a course reading list':'Syllabus recommendations'}</h2><p>Upload your syllabus to discover books matched to each unit and topic in your course.</p><button class=primary onclick="upload()">${icon('upload')} Upload syllabus</button></div>
 <div class=row><h2>${results.length?"Recommended for you":"Computer science picks"}</h2><button onclick="go(${results.length?2:1})">View all ${icon('arrow-right')}</button></div>`+grid(results.length?[...new Map(results.flatMap(r=>r.books).map(b=>[b.isbn,b])).values()].slice(0,4):books.slice(0,4))
 if(page===1){
 const list=books.filter(b=>q.value.trim().toLowerCase().split(/\s+/).every(w=>[b.title,b.author,b.subject,b.isbn,b.topics].join(' ').toLowerCase().includes(w)))
 html+='<p>'+list.length+' titles in the sample catalog</p>'+grid(list)
 }
 if(faculty&&page===0)html+='<div class=row><h2>Course reading list</h2></div>'+(saved.length?grid(books.filter(b=>saved.includes(b.isbn))):'<p>Bookmark a book to add it to your list.</p>')
 if(admin&&(page===0||page===2)){
 const directory=document.querySelector('#directory').content
 const members=directory.childElementCount
 const free=books.reduce((n,b)=>n+b.free,0),total=books.reduce((n,b)=>n+b.total,0)
 html=page===0?`<h1>Admin dashboard</h1><p>Library overview</p><div class=grid>${[['Book titles',books.length],['Available copies',free],['Issued copies',total-free],['Members',members]].map(([name,n])=>`<div class=stats>${name}<h2>${n}</h2></div>`).join('')}</div><div class=row><h2>Recent registrations</h2><button onclick="go(2)">All members →</button></div>`:'<h1>Members</h1>'
 html+=Array.from(directory.children).slice(0,page===0?5:members).map(x=>x.outerHTML).join('')
 }
 if(page===2&&!admin)html+=`<p>Ranked by the number of matching catalog topics in each unit.</p><button class=primary onclick="upload()">New syllabus</button>`+results.map(r=>'<div class=row><h2>'+r.unit+'</h2></div>'+grid(r.books)).join('')
 if(page===3)html+='<p>Bookmarks saved on this device.</p>'+(saved.length?grid(books.filter(b=>saved.includes(b.isbn))):'<button class=primary onclick="go(1)">Browse books</button>')
 if(page===0||page===4)html+='<div class=row><h2>Recent searches</h2></div>'+(recent.length?recent.map((x,i)=>`<button class=history onclick="searchAgain(${i})">${icon('history')}<span></span></button>`).join(''):'<p>Your searches will appear here.</p>')
 content.innerHTML=html
 document.querySelectorAll('.history span').forEach((s,i)=>s.textContent=recent[i])
 lucide.createIcons()
}
function searchAgain(i){q.value=recent[i];page=1;render();scrollTo(0,0)}
q.oninput=()=>{page=1;render()}
q.onchange=()=>{
 if(q.value.trim()){recent=[...new Set([q.value.trim(),...recent])].slice(0,8);localStorage[key+'recent']=JSON.stringify(recent)}
}
document.onkeydown=e=>{if(e.key==='/'&&!dialog.open&&document.activeElement!==q){e.preventDefault();q.focus()}}
function modal(html){dialog.querySelector('article').innerHTML=html;dialog.showModal()}
function profile(){modal(`<h2>${safe(account.name)}</h2><p>${safe(account.id)} · ${account.role}<br>${safe(account.department)}</p><form method=post action="/logout"><input type=hidden name=csrf value="${csrf}"><button class=primary>Sign out</button></form>`)}
function info(){modal('<h2>Library help</h2><p>Search by title, ISBN, author or topic. Bookmark titles to save them on this device. Select your profile to sign out.</p>')}
function detail(id){
 const b=books.find(x=>x.isbn===id)
 modal(`<img src="/static/${id}.jpg" alt=""><h2>${b.title}</h2><p>${b.author}<br>${b.publisher} · ${b.edition} edition<br>ISBN ${id}</p>${b.topics}<p>${b.free} available · ${b.total-b.free} issued · ${b.total} total</p><button class=primary onclick="toggle('${id}');dialog.close()">${saved.includes(id)?'Remove from saved':'Save book'}</button>`)
}
function upload(){
 modal(`<h2>Upload syllabus</h2><p>Choose a text-based PDF, DOCX or TXT file up to 5 MB, or paste your topics below.</p><form><input type=file aria-label="Syllabus file" name=file accept=".pdf,.docx,.txt"><textarea rows=5 name=text aria-label="Syllabus text" placeholder="Unit I: Sorting, Data Structures&#10;Unit II: Machine Learning"></textarea><button class=primary>Find books</button><p role=alert></p></form>`)
 dialog.querySelector('form').onsubmit=async e=>{
 e.preventDefault();const form=e.target
 form.querySelector('button').disabled=true
 try{
 const body=new FormData(form);body.append('csrf',csrf);const res=await fetch('/match',{method:'POST',body})
 if(!res.ok)throw Error()
 results=await res.json();dialog.close();go(2)
 }catch{form.querySelector('p').textContent='Enter topics or select a readable syllabus under 5 MB.'}
 finally{form.querySelector('button').disabled=false}
 }
}
fetch('/books').then(r=>r.json()).then(data=>{books=data;render()}).catch(()=>content.textContent='Catalog unavailable. Reload to try again.')

window.onpageshow=e=>{if(e.persisted)location.reload()}
