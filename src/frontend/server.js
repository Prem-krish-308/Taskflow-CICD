const express = require('express');
const { createProxyMiddleware } = require('http-proxy-middleware');
const app = express();
const port = process.env.PORT || 3000;
const taskUrl = process.env.TASK_SERVICE_URL || 'http://localhost:5001';
const analyticsUrl = process.env.ANALYTICS_SERVICE_URL || 'http://localhost:5002';

const metrics = new Map();
app.use((req,res,next)=>{const start=process.hrtime.bigint();res.on('finish',()=>{if(req.path==='/metrics')return;const route=req.path.startsWith('/api/tasks')?'/api/tasks':req.path==='/api/stats'?'/api/stats':'other';const key=`route="${route}",status="${res.statusCode}"`;const v=metrics.get(key)||[0,0];v[0]++;v[1]+=Number(process.hrtime.bigint()-start)/1e9;metrics.set(key,v);});next();});
app.get('/metrics',(_req,res)=>{let lines=['# TYPE taskflow_http_requests_total counter','# TYPE taskflow_http_request_duration_seconds_sum counter'];for(const [k,v] of metrics){lines.push(`taskflow_http_requests_total{${k}} ${v[0]}`,`taskflow_http_request_duration_seconds_sum{${k}} ${v[1]}`);}res.type('text/plain').send(lines.join('\n')+'\n');});
app.get('/health', (_req, res) => res.json({status:'ok', service:'frontend'}));

app.use(createProxyMiddleware({
  pathFilter: '/api',
  router: (req) => {
    if (req.path.startsWith('/api/tasks')) {
      return taskUrl;
    }
    if (req.path.startsWith('/api/stats')) {
      return analyticsUrl;
    }
    return taskUrl;
  },
  changeOrigin: true
}));

app.use(express.static('public'));
app.listen(port, '0.0.0.0', () => console.log(`Frontend listening on ${port}`));
