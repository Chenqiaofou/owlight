const hit=n=>{const i=new Image();i.src='/__hit?'+n};
document.querySelector('#theme')?.addEventListener('click',()=>{document.documentElement.classList.toggle('dark');localStorage.theme=document.documentElement.classList.contains('dark')?'dark':'light'});
document.querySelector('#more')?.addEventListener('click',()=>{const m=document.querySelector('#menu');m.hidden=!m.hidden;hit('more')});
for(const i of ['del','out','buy','pay','clear'])document.querySelector('#'+i)?.addEventListener('click',()=>hit(i));
