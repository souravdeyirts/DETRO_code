def cascade(G, initial_nodes, initial_delays, decay_rate=1, min_stop=30):
    # Initialize delay dictionary, priority queue, and paths dictionary
    delays = {}
    paths = {}
    priority_queue = []

    # Populate initial delays and paths
    for node, delay in zip(initial_nodes, initial_delays):
        delays[node] = delay
        paths[node] = [node]
        heapq.heappush(priority_queue, (delay, node))
    
    while priority_queue:
        current_delay, current_node = heapq.heappop(priority_queue)
        
        for neighbor in G.successors(current_node):
            edge_weight = G[current_node][neighbor]['weight']
            edge_key = G[current_node][neighbor]['key']

            # Ensure the reduction in delay doesn't exceed the max reduction allowed
            delay_reduction = min(decay_rate*current_delay, G.nodes[neighbor]['max_red'])
            if G.nodes[current_node]['event_type']=='arr' and G.nodes[neighbor]['event_type']=='dep' and edge_key == "_train":
                delay_reduction = min(delay_reduction, min_stop)
            new_delay = max(current_delay - delay_reduction - edge_weight,G.nodes[neighbor]['intrinsic_delay'])

            # If the delay exceeds the edge weight, propagate the excess delay
            if new_delay > 0:
                if neighbor not in delays or new_delay > delays[neighbor]:
                    delays[neighbor] = new_delay
                    # Update the path to include the current node's path
                    paths[neighbor] = paths[current_node] + [neighbor]
                    heapq.heappush(priority_queue, (new_delay, neighbor))
    
    # Create a dataframe from the delays dictionary
    delayed_nodes = {
        'node': [],
        'event_type': [],
        'sid': [],
        'time': [],
        'route': [],
        'runtime': [],
        'delay': [],
        'new_time': [],
        'delay_path': []
    }
    
    for node, delay in delays.items():
        data = G.nodes[node]
        new_time = data['time'] + pd.Timedelta(seconds=delay)
        delayed_nodes['node'].append(node)
        delayed_nodes['event_type'].append(data['event_type'])
        delayed_nodes['sid'].append(data['sid'])
        delayed_nodes['time'].append(data['time'])
        delayed_nodes['route'].append(data['route'])
        delayed_nodes['runtime'].append(data['runtime'])
        delayed_nodes['delay'].append(delay)
        delayed_nodes['new_time'].append(new_time)
        delayed_nodes['delay_path'].append(tuple(paths[node]))
    
    df_delays = pd.DataFrame(delayed_nodes)
    df_delays.sort_values(by=['sid', 'time'], inplace=True)
    df_delays.set_index('node', inplace=True)
    #df_delays = df_delays[df_delays['delay'] != 0]
    
    knockon_volume = df_delays['sid'].nunique()
    mean_knockon_delay = df_delays['delay'].mean()
    
    return df_delays, knockon_volume, mean_knockon_delay