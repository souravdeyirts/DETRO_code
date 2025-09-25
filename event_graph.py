def event_graph(tt, rl, nw):
    
    tt2 = tt.copy()
    rl2 = rl.copy()
    nw2 = nw.copy()
    
    times = {'start':time.time()}
    
    #tt2['prev_dep'] = tt2.groupby(['sid'])['sch_dep'].apply(lambda x: x.shift(1))
    tt2['prev_dep'] = tt2.groupby('sid')['sch_dep'].shift(1)
    #tt2['next_arr'] = tt2.groupby(['sid'])['sch_arr'].apply(lambda x: x.shift(-1))
    tt2['next_arr'] = tt2.groupby('sid')['sch_arr'].shift(-1)
    tt2['arr_rtime'] = (tt2['sch_arr']-tt2['prev_dep']).dt.total_seconds()
    tt2['dep_rtime'] = (tt2['next_arr']-tt2['sch_dep']).dt.total_seconds()
    
    times['nodes and runtimes'] = time.time()

    tt2.drop(['prev_dep','next_arr'], axis=1, inplace=True)
    
    times['paths'] = time.time()

    tt2['full_arr_dist'] = tt2.apply(lambda r: nx.path_weight(nw2, r.arr_path, weight='dist') if r.arr_path is not np.nan else 0, axis=1)
    tt2['full_dep_dist'] = tt2.apply(lambda r: nx.path_weight(nw2, r.dep_path, weight='dist') if r.dep_path is not np.nan else 0, axis=1)
    
    times['full distances'] = time.time()

    tt2['arr_route'] = tt2.apply(lambda r: r.arr_path[-2:] if r.arr_path is not np.nan else np.nan, axis=1)
    tt2['dep_route'] = tt2.apply(lambda r: r.dep_path[:2] if r.dep_path is not np.nan else np.nan, axis=1)
    
    times['routes'] = time.time()

    tt2['part_arr_dist'] = tt2.apply(lambda r: round(nx.path_weight(nw2, r.arr_route, weight='dist'), 2) if r.arr_route is not np.nan else 0, axis=1)
    tt2['part_dep_dist'] = tt2.apply(lambda r: round(nx.path_weight(nw2, r.dep_route, weight='dist'), 2) if r.dep_route is not np.nan else 0, axis=1)

    times['partial distances'] = time.time()
    
    tt2['dep_tts'] = round(3600*tt2['full_dep_dist']/tt2['dep_rtime'])
    tt2['arr_tts'] = round(3600*tt2['full_arr_dist']/tt2['arr_rtime'])

    times['tts'] = time.time()
    
    tt2['dep_prtime'] = round(tt2['dep_rtime']*tt2['part_dep_dist']/tt2['full_dep_dist'], 2)
    tt2['arr_prtime'] = round(tt2['arr_rtime']*tt2['part_arr_dist']/tt2['full_arr_dist'], 2)


    times['partial runtimes'] = time.time()
    
    tt2['arr_mps'] = tt2['arr_path'].apply(
        lambda x: min((nw2[u][v].get('mps', np.nan) for u, v in zip(x[:-1], x[1:])), default=np.nan) if x is not np.nan else np.nan)
    tt2['dep_mps'] = tt2['dep_path'].apply(
        lambda x: min((nw2[u][v].get('mps', np.nan) for u, v in zip(x[:-1], x[1:])), default=np.nan) if x is not np.nan else np.nan)

    times['mps'] = time.time()
    
    tt2.drop(['arr_path','dep_path'], axis=1, inplace=True)

    #tt2['arr_mpms'] = tt2.apply(lambda r: min(1.2*r['arr_tts'], r['arr_mps']), axis=1)
    tt2[['arr_mpms','dep_mpms']] = [[min(1.2*a, b),min(1.2*x, y)] for a,b,x,y in zip(tt2['arr_tts'], tt2['arr_mps'], tt2['dep_tts'], tt2['dep_mps'])] 
    #tt2['dep_mpms'] = tt2.apply(lambda r: min(1.2*r['dep_tts'], r['dep_mps']), axis=1)
    tt2['arr_maxred'] = tt2.apply(lambda r: np.floor(r['arr_prtime'] - 3600 * r['part_arr_dist'] / r['arr_mpms']), axis=1)
    tt2['dep_maxred'] = tt2.apply(lambda r: np.floor(r['dep_prtime'] - 3600 * r['part_dep_dist'] / r['dep_mpms']), axis=1)
    tt2['arr_full_maxred'] = tt2.apply(lambda r: np.floor(r['arr_rtime'] - 3600 * r['full_arr_dist'] / r['arr_mpms']), axis=1)
    tt2['dep_full_maxred'] = tt2.apply(lambda r: np.floor(r['dep_rtime'] - 3600 * r['full_dep_dist'] / r['dep_mpms']), axis=1)

    times['mpms, maxreds'] = time.time()
    
    arr = tt2[['sid','stn','sch_arr','arr_route','arr_rtime','arr_prtime','arr_tts','arr_mpms','arr_maxred', 'arr_full_maxred']].dropna()
    arr['event_type'] = 'arr'
    arr.columns = ['sid','stn','time','route','full_runtime','runtime','tts','mps','max_red','full_max_red','event_type']
    arr = arr[['event_type','sid','stn','time','route','runtime','full_runtime','tts','mps','max_red','full_max_red']]

    dep = tt2[['sid','stn','sch_dep','dep_route','dep_rtime','dep_prtime','dep_tts','dep_mpms','dep_maxred', 'dep_full_maxred']].dropna()
    dep['event_type'] = 'dep'
    dep.columns = ['sid','stn','time','route','full_runtime','runtime','tts','mps','max_red','full_max_red','event_type']
    dep = dep[['event_type','sid','stn','time','route','runtime','full_runtime','tts','mps','max_red','full_max_red']]

    times['created arr and dep dfs'] = time.time()
    
    events = pd.concat([arr, dep], ignore_index=True)
    events['route'] = events['route'].apply(lambda x: tuple(x))
    events = events.groupby(['event_type', 'route']).apply(lambda x: x.sort_values('time')).reset_index(drop=True)
    events.reset_index(inplace=True)
    events.rename({'index':'node'}, axis=1, inplace=True)

    times['merged into events df'] = time.time()
    
    G2 = nx.DiGraph()
    G2.add_nodes_from((node, data) for node, data in events.set_index('node').to_dict(orient='index').items())

    times['initialize graph and add nodes'] = time.time()
    
    rl2[['end_route', 'start_route']] = [[tuple(ast.literal_eval(x)),tuple(ast.literal_eval(y))]  for x,y in zip(rl2['end_route'].values, rl2['start_route'].values)]
    
    rl2[['sid_node','nsid_node']] = rl2.apply(lambda r: (nodes(G2, sid=r['sid'], event_type='arr', stn=r['end_route'][1])[0],
                                                       nodes(G2, sid=r['nsid'], event_type='dep', stn=r['start_route'][0])[0]), axis=1, result_type='expand')
    
    times['link edge calculation'] = time.time()
    
    G2.add_edges_from(rl2.apply(lambda row: (int(row['sid_node']), int(row['nsid_node']), {'weight': row['dep_slack'], 'key': '_link'}), axis=1).tolist())

    times['added link edges'] = time.time()
    
    events['next_node'] = events['node'].shift(-1)
    events['weight'] = [np.round(max(a, b)) for a, b in zip(events['time'].diff().dt.total_seconds().shift(-1)-events['runtime'], events['runtime'])]
    
    routes = events[((events['route']==events['route'].shift(-1))&(events['event_type']==events['event_type'].shift(-1)))][['node','next_node','weight']]
    routes['next_node'] = routes['next_node'].astype(int)
    
    
    times['route edge calculation'] = time.time()
    
    G2.add_edges_from(routes.apply(lambda row: (int(row['node']), int(row['next_node']), {'key': '_route', 'weight': row['weight']}), axis=1).tolist())

    times['added route edges'] = time.time()
    
    events = events.groupby(['sid']).apply(lambda x: x.sort_values('time')).reset_index(drop=True)
    events['next_node'] = events['node'].shift(-1)
    trains = events[(events['sid']==events['sid'].shift(-1))][['node','next_node']]
    trains['next_node'] = trains['next_node'].astype(int)
    
    times['train links calculation'] = time.time()
    
    G2.add_edges_from(trains.apply(lambda row: (int(row['node']), int(row['next_node']), {'key': '_train', 'weight': 0}), axis=1).tolist())

    times['added train edges'] = time.time()
    
    '''for u, v, d in G2.edges(data=True):
        u_attrs = G2.nodes[u]
        v_attrs = G2.nodes[v]

        if u_attrs['event_type'] == 'dep' and v_attrs['event_type'] == 'dep' and u_attrs['route'] == v_attrs['route']:
            new_weight = max(d['weight'] - u_attrs['runtime'], u_attrs['runtime'])
            G2[u][v]['weight'] = new_weight

        elif u_attrs['event_type'] == 'arr' and v_attrs['event_type'] == 'arr' and u_attrs['route'] == v_attrs['route']:
            new_weight = max(d['weight'] - v_attrs['runtime'], v_attrs['runtime'])
            G2[u][v]['weight'] = new_weight'''

    times['final']= time.time()

    #add new edge attribute 'flipped' set to 0, to check if edge gets flipped later to account for precedence
    nx.set_edge_attributes(G2, 0, 'flipped')
    nx.set_node_attributes(G2, {n: G2.nodes[n]['time'] for n in G2.nodes}, 'effective_time')
    
    nx.set_node_attributes(G2, 0, 'intrinsic_delay')
    events.set_index('node', inplace=True)

    
    return G2, events